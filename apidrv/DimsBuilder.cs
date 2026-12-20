using System;
using System.IO;
using System.Collections.Generic;
using System.Text.Json;
using KompasAPI7;
using Kompas6Constants;

/// <summary>Ставит размеры в активный чертёж штатными объектами КОМПАС (API7).</summary>
static class DimsBuilder
{
    public static void Run(string path)
    {
        object o7 = null;
        try
        {
            Guid clsid;
            Ole32.CLSIDFromProgID("KOMPAS.Application.7", out clsid);
            Ole32.GetActiveObject(ref clsid, IntPtr.Zero, out o7);
        }
        catch (Exception e) { Console.WriteLine("attach fail: " + e.Message.Split('\n')[0]); return; }
        var app = (IApplication)o7;

        IDrawingDocument doc = app.ActiveDocument as IDrawingDocument;
        if (doc == null)
        {
            var docs = (IDocuments)app.Documents;
            foreach (var o in docs)
            {
                doc = o as IDrawingDocument;
                if (doc != null) break;
            }
        }
        if (doc == null) { Console.WriteLine("no doc"); return; }

        var view = doc.ViewsAndLayersManager.Views.ViewByNumber[0];
        var sym = view as ISymbols2DContainer;
        if (sym == null) { Console.WriteLine("no symbols"); return; }

        using var json = JsonDocument.Parse(File.ReadAllText(path));

        if (json.RootElement.TryGetProperty("docsettings", out var ds))
        {
            var st = doc.DocumentSettings as IDrawingDocumentSettings;
            if (st != null)
            {
                if (ds.TryGetProperty("sheet_auto_number", out var v)) st.SheetAutoNumber = v.GetBoolean();
                if (ds.TryGetProperty("sheet_first_number", out v)) st.SheetFirstNumber = v.GetInt32();
                if (ds.TryGetProperty("sheet_auto_count", out v)) st.SheetAutoCount = v.GetBoolean();
                if (ds.TryGetProperty("sheets_count", out v)) st.SheetsCount = v.GetInt32();
                try { doc.LayoutSheets.ItemByNumber[1]?.Update(); } catch { }
                Console.WriteLine($"docsettings: num={st.SheetAutoNumber}/{st.SheetFirstNumber} count={st.SheetAutoCount}/{st.SheetsCount}");
            }
        }

        int n = 0;
        if (json.RootElement.TryGetProperty("dims", out var dimsArr))
        foreach (var e in dimsArr.EnumerateArray())
        {
            double g(JsonElement el, string k) =>
                el.TryGetProperty(k, out var v) ? v.GetDouble() : 0.0;
            string s(JsonElement el, string k) =>
                el.TryGetProperty(k, out var v) ? v.GetString() : null;

            var kind = s(e, "kind") ?? "line";
            IDimensionText txt;

            if (kind == "diam")
            {
                var dd = sym.DiametralDimensions.Add();
                dd.Xc = g(e, "xc");
                dd.Yc = g(e, "yc");
                dd.Radius = g(e, "r");
                if (e.TryGetProperty("angle", out var an)) dd.Angle = an.GetDouble();
                txt = (IDimensionText)dd;
            }
            else
            {
                var ld = sym.LineDimensions.Add();
                ld.X1 = g(e, "x1"); ld.Y1 = g(e, "y1");
                ld.X2 = g(e, "x2"); ld.Y2 = g(e, "y2");
                ld.X3 = g(e, "x3"); ld.Y3 = g(e, "y3");
                txt = (IDimensionText)ld;
            }

            if (e.TryGetProperty("sign", out var sg)) txt.Sign = sg.GetInt32();
            if (e.TryGetProperty("nominal", out var nm))
            {
                txt.AutoNominalValue = false;
                txt.NominalValue = nm.GetDouble();
            }

            var tol = s(e, "tol");
            bool hasDev = e.TryGetProperty("hi", out _);
            if (hasDev)
            {
                txt.DeviationOn = true;
                txt.InitDeviations(g(e, "hi"), g(e, "lo"));
            }
            if (tol != null)
            {
                txt.ToleranceOn = true;
                txt.Tolerance = tol;
            }
            if (e.TryGetProperty("no_dev", out var nd) && nd.GetBoolean())
            {
                txt.DeviationOn = false;
            }

            if (txt is IDrawingObject dobj) dobj.Update();
            n++;
        }

        if (json.RootElement.TryGetProperty("tols", out var tols))
        {
            int k = 0;
            foreach (var e in tols.EnumerateArray())
            {
                double g(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetDouble() : 0.0;
                string s(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetString() : null;

                var t = (ITolerance)sym.Tolerances.Add();
                var br = t as IBranchs;
                if (br != null)
                {
                    br.X0 = g(e, "x");
                    br.Y0 = g(e, "y");
                    br.AddBranchByPoint(0, g(e, "x2"), g(e, "y2"));
                }
                var tp = (IToleranceParam)t;
                tp.Value = s(e, "value") ?? "";
                if (e.TryGetProperty("sign", out var sg2)) tp.Sign = sg2.GetInt32();
                var b1 = s(e, "base");
                if (!string.IsNullOrEmpty(b1)) tp.BaseValue1.Str = b1;
                var b2 = s(e, "base2");
                if (!string.IsNullOrEmpty(b2)) tp.BaseValue2.Str = b2;
                ((IDrawingObject)t).Update();
                k++;
            }
            Console.WriteLine("tols placed: " + k + " branchs=" + (sym.Tolerances.Count > 0 ? (((sym.Tolerances.Tolerance[0] as IBranchs) != null) ? "yes" : "no") : "-"));
        }

        if (json.RootElement.TryGetProperty("bases", out var bases))
        {
            int k = 0;
            foreach (var e in bases.EnumerateArray())
            {
                double g(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetDouble() : 0.0;
                string s(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetString() : null;

                var b = (IBase)sym.Bases.Add();
                b.AutoSorted = false;
                b.DrawType = e.TryGetProperty("draw_type", out var dt) ? dt.GetBoolean() : true;
                b.X0 = g(e, "x0");
                b.Y0 = g(e, "y0");
                b.BranchX = g(e, "bx");
                b.BranchY = g(e, "by");
                b.Text.Str = s(e, "text") ?? "А";
                ((IDrawingObject)b).Update();
                k++;
            }
            Console.WriteLine("bases placed: " + k);
        }

        if (json.RootElement.TryGetProperty("stamp_cells", out var sc))
        {
            ILayoutSheet ls = doc.LayoutSheets.ItemByNumber[1];
            if (ls == null)
            {
                foreach (var objSheet in doc.LayoutSheets)
                {
                    ls = objSheet as ILayoutSheet;
                    if (ls != null) break;
                }
            }
            var st = ls?.Stamp;
            if (st != null)
            {
                foreach (var prop in sc.EnumerateObject())
                {
                    if (int.TryParse(prop.Name, out int cid))
                        st.Text[cid].Str = prop.Value.GetString() ?? "";
                }
                st.Update();
                Console.WriteLine("stamp_cells updated");
            }
        }

        if (json.RootElement.TryGetProperty("leaders", out var leads))
        {
            int k = 0;
            foreach (var e in leads.EnumerateArray())
            {
                double g(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetDouble() : 0.0;
                string s(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetString() : null;

                var ld = (ILeader)sym.Leaders.Add((Kompas6Constants.DrawingObjectTypeEnum)20);
                var br = ld as IBranchs;
                if (br != null)
                {
                    br.X0 = g(e, "x");
                    br.Y0 = g(e, "y");
                    if (e.TryGetProperty("points", out var lpts))
                    {
                        var flat = new List<double>();
                        foreach (var p in lpts.EnumerateArray())
                        {
                            flat.Add(p[0].GetDouble());
                            flat.Add(p[1].GetDouble());
                        }
                        if (flat.Count == 2) br.AddBranchByPoint(0, flat[0], flat[1]);
                        else br.AddBranch(0, flat.ToArray());
                    }
                    else
                    {
                        br.AddBranchByPoint(0, g(e, "x2"), g(e, "y2"));
                    }
                }
                if (e.TryGetProperty("shelf", out var shf)) ld.ShelfDirection = (ksShelfDirectionEnum)shf.GetInt32();
                if (e.TryGetProperty("arrow", out var arw)) ((IBaseLeader)ld).ArrowType = (ksArrowEnum)arw.GetInt32();
                var text = ld.TextOnShelf;
                if (text != null && s(e, "text") != null) text.Str = s(e, "text");
                ((IDrawingObject)ld).Update();
                k++;
            }
            Console.WriteLine("leaders placed: " + k);
        }

        if (json.RootElement.TryGetProperty("roughs", out var roughs))
        {
            int k = 0;
            foreach (var e in roughs.EnumerateArray())
            {
                double g(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetDouble() : 0.0;
                string s(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetString() : null;

                var r = sym.Roughs.Add();
                var ro = (IRough)r;
                var rp = (IRoughParams)r;
                rp.SignType = (ksRoughSignEnum)(int)g(e, "sign");
                rp.ProcessingByContour = false;
                rp.RoughParamText.Str = s(e, "s") ?? "Ra 0,8";
                rp.ProcessText.Str = "";
                rp.BaseLengthText.Str = "";
                rp.TrendText.Str = "";
                rp.ShelfDirection = ksShelfDirectionEnum.ksLSNone;
                rp.LeaderLength = 0;
                rp.LeaderAngle = 0;
                rp.ArrowType = ksArrowEnum.ksWithoutArrow;
                rp.ArrowInside = false;
                ro.BranchX0 = g(e, "x");
                ro.BranchY0 = g(e, "y");
                ro.ShelfX = g(e, "x");
                ro.ShelfY = g(e, "y");
                if (e.TryGetProperty("angle", out var av))
                {
                    try { ((dynamic)r).Angle = av.GetDouble(); } catch { }
                }
                ((IDrawingObject)r).Update();
                k++;
            }
            Console.WriteLine("roughs placed: " + k);
        }

        if (json.RootElement.TryGetProperty("positions", out var positions))
        {
            int k = 0;
            foreach (var e in positions.EnumerateArray())
            {
                double g(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetDouble() : 0.0;
                string s(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetString() : null;
                int ai(JsonElement el, string key, int def) =>
                    el.TryGetProperty(key, out var v) ? v.GetInt32() : def;

                var obj = sym.Leaders.Add((DrawingObjectTypeEnum)21);
                var pl = (IPositionLeader)obj;
                var br = (IBranchs)obj;
                br.X0 = g(e, "x");
                br.Y0 = g(e, "y");
                pl.Form = ksPositionLederFormEnum.ksPLSingleText;
                pl.ShelfVisible = true;
                pl.TextDirection = true;
                pl.Horizontally = true;
                pl.ShelfDirection = (ksShelfDirectionEnum)ai(e, "shelf", 1);
                pl.Positions.Str = s(e, "s") ?? "1";
                pl.UnderPositionText.Str = "";
                ((IBaseLeader)obj).ArrowType = (ksArrowEnum)ai(e, "arrow", 1);
                int idx = 0;
                foreach (var p in e.GetProperty("branches").EnumerateArray())
                {
                    var flat = new List<double>();
                    foreach (var pt in p.EnumerateArray())
                    {
                        flat.Add(pt[0].GetDouble());
                        flat.Add(pt[1].GetDouble());
                    }
                    if (flat.Count == 2) br.AddBranchByPoint(idx, flat[0], flat[1]);
                    else if (flat.Count > 2) br.AddBranch(idx, flat.ToArray());
                    idx++;
                }
                ((IDrawingObject)obj).Update();
                k++;
            }
            Console.WriteLine("positions placed: " + k);
        }

        if (json.RootElement.TryGetProperty("cutlines", out var cutlines))
        {
            int k = 0;
            foreach (var e in cutlines.EnumerateArray())
            {
                double g(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetDouble() : 0.0;
                string s(JsonElement el, string key) =>
                    el.TryGetProperty(key, out var v) ? v.GetString() : null;

                var obj = sym.CutLines.Add();
                var cl = (ICutLine)obj;
                cl.AutoSorted = false;
                cl.AutoSheet = false;
                cl.AutoZone = false;
                cl.AdditionalTextPos = false;
                var pts = new List<double>();
                foreach (var p in e.GetProperty("pts").EnumerateArray())
                {
                    pts.Add(p[0].GetDouble());
                    pts.Add(p[1].GetDouble());
                }
                cl.ArrowPos = e.TryGetProperty("arrowpos", out var ap) ? ap.GetBoolean() : false;
                cl.ArrowType = ksArrowEnum.ksArrow;
                cl.Text.Str = s(e, "s") ?? "А";
                cl.AdditionalText.Str = "";
                var arr = pts.ToArray();
                cl.Points = arr;
                if (e.TryGetProperty("x1", out var vx1)) cl.X1 = vx1.GetDouble();
                if (e.TryGetProperty("y1", out var vy1)) cl.Y1 = vy1.GetDouble();
                if (e.TryGetProperty("x2", out var vx2)) cl.X2 = vx2.GetDouble();
                if (e.TryGetProperty("y2", out var vy2)) cl.Y2 = vy2.GetDouble();
                ((IDrawingObject)obj).Update();
                k++;
            }
            Console.WriteLine("cutlines placed: " + k);
        }

        Console.WriteLine("dims placed: " + n);
    }
}
