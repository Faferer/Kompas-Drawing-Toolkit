using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using Kompas6Constants;
using KompasAPI7;

/// <summary>Ставит размеры и обозначения в активный чертёж штатными объектами КОМПАС (API7).</summary>
static class DimsBuilder
{
    static double G(JsonElement el, string k, double def = 0.0)
        => el.TryGetProperty(k, out var v) ? v.GetDouble() : def;

    static string? S(JsonElement el, string k)
        => el.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    static int I(JsonElement el, string k, int def = 0)
        => el.TryGetProperty(k, out var v) ? v.GetInt32() : def;

    public static int Run(string path)
    {
        if (!File.Exists(path))
        {
            Console.Error.WriteLine("file not found: " + path);
            return 2;
        }

        object o7;
        try
        {
            Ole32.CLSIDFromProgID("KOMPAS.Application.7", out var clsid);
            Ole32.GetActiveObject(ref clsid, IntPtr.Zero, out o7);
        }
        catch (Exception e)
        {
            Console.Error.WriteLine("attach fail: " + e.Message.Split('\n')[0]);
            return 3;
        }

        var app = (IApplication)o7;
        IDrawingDocument? doc = app.ActiveDocument as IDrawingDocument;
        if (doc == null)
        {
            var docs = (IDocuments)app.Documents;
            foreach (var o in docs)
            {
                doc = o as IDrawingDocument;
                if (doc != null) break;
            }
        }
        if (doc == null)
        {
            Console.Error.WriteLine("no active drawing doc");
            return 4;
        }

        var view = doc.ViewsAndLayersManager.Views.ViewByNumber[0];
        var sym = view as ISymbols2DContainer;
        if (sym == null)
        {
            Console.Error.WriteLine("no symbols container");
            return 4;
        }

        using var json = JsonDocument.Parse(File.ReadAllText(path));
        var root = json.RootElement;
        int errors = 0;

        if (root.TryGetProperty("docsettings", out var ds))
        {
            try
            {
                var st = doc.DocumentSettings as IDrawingDocumentSettings;
                if (st != null)
                {
                    if (ds.TryGetProperty("sheet_auto_number", out var v)) st.SheetAutoNumber = v.GetBoolean();
                    if (ds.TryGetProperty("sheet_first_number", out v)) st.SheetFirstNumber = v.GetInt32();
                    if (ds.TryGetProperty("sheet_auto_count", out v)) st.SheetAutoCount = v.GetBoolean();
                    if (ds.TryGetProperty("sheets_count", out v)) st.SheetsCount = v.GetInt32();
                    try { FirstSheet(doc)?.Update(); } catch { }
                    Console.WriteLine($"docsettings: num={st.SheetAutoNumber}/{st.SheetFirstNumber} count={st.SheetAutoCount}/{st.SheetsCount}");
                }
            }
            catch (Exception ex)
            {
                errors++;
                Console.Error.WriteLine("docsettings fail: " + ex.Message);
            }
        }

        int n = 0;
        if (root.TryGetProperty("dims", out var dimsArr))
        {
            foreach (var e in dimsArr.EnumerateArray())
            {
                try
                {
                    var kind = S(e, "kind") ?? "line";
                    IDimensionText txt;

                    if (kind == "diam")
                    {
                        var dd = sym.DiametralDimensions.Add();
                        dd.Xc = G(e, "xc");
                        dd.Yc = G(e, "yc");
                        dd.Radius = G(e, "r");
                        if (e.TryGetProperty("angle", out var an)) dd.Angle = an.GetDouble();
                        txt = (IDimensionText)dd;
                    }
                    else
                    {
                        var ld = sym.LineDimensions.Add();
                        ld.X1 = G(e, "x1"); ld.Y1 = G(e, "y1");
                        ld.X2 = G(e, "x2"); ld.Y2 = G(e, "y2");
                        ld.X3 = G(e, "x3"); ld.Y3 = G(e, "y3");
                        txt = (IDimensionText)ld;
                    }

                    if (e.TryGetProperty("sign", out var sg)) txt.Sign = sg.GetInt32();
                    if (e.TryGetProperty("nominal", out var nm))
                    {
                        txt.AutoNominalValue = false;
                        txt.NominalValue = nm.GetDouble();
                    }

                    var tol = S(e, "tol");
                    if (e.TryGetProperty("hi", out _))
                    {
                        txt.DeviationOn = true;
                        txt.InitDeviations(G(e, "hi"), G(e, "lo"));
                    }
                    if (tol != null)
                    {
                        txt.ToleranceOn = true;
                        txt.Tolerance = tol;
                    }
                    if (e.TryGetProperty("no_dev", out var nd) && nd.GetBoolean())
                        txt.DeviationOn = false;

                    if (txt is IDrawingObject dobj) dobj.Update();
                    n++;
                }
                catch (Exception ex)
                {
                    errors++;
                    Console.Error.WriteLine("dim fail: " + ex.Message);
                }
            }
        }

        if (root.TryGetProperty("tols", out var tols))
        {
            int k = 0;
            foreach (var e in tols.EnumerateArray())
            {
                try
                {
                    var t = (ITolerance)sym.Tolerances.Add();
                    if (t is IBranchs br)
                    {
                        br.X0 = G(e, "x");
                        br.Y0 = G(e, "y");
                        br.AddBranchByPoint(0, G(e, "x2"), G(e, "y2"));
                    }
                    var tp = (IToleranceParam)t;
                    tp.Value = S(e, "value") ?? "";
                    if (e.TryGetProperty("sign", out var sg2)) tp.Sign = sg2.GetInt32();
                    var b1 = S(e, "base");
                    if (!string.IsNullOrEmpty(b1) && tp.BaseValue1 != null) tp.BaseValue1.Str = b1;
                    var b2 = S(e, "base2");
                    if (!string.IsNullOrEmpty(b2) && tp.BaseValue2 != null) tp.BaseValue2.Str = b2;
                    ((IDrawingObject)t).Update();
                    k++;
                }
                catch (Exception ex)
                {
                    errors++;
                    Console.Error.WriteLine("tol fail: " + ex.Message);
                }
            }
            string hasBranch = sym.Tolerances.Count > 0 && (sym.Tolerances.Tolerance[0] is IBranchs) ? "yes" : "no";
            if (sym.Tolerances.Count == 0) hasBranch = "-";
            Console.WriteLine("tols placed: " + k + " branchs=" + hasBranch);
        }

        if (root.TryGetProperty("bases", out var bases))
        {
            int k = 0;
            foreach (var e in bases.EnumerateArray())
            {
                try
                {
                    var b = (IBase)sym.Bases.Add();
                    b.AutoSorted = false;
                    b.DrawType = e.TryGetProperty("draw_type", out var dt) ? dt.GetBoolean() : true;
                    b.X0 = G(e, "x0");
                    b.Y0 = G(e, "y0");
                    b.BranchX = G(e, "bx");
                    b.BranchY = G(e, "by");
                    if (b.Text != null) b.Text.Str = S(e, "text") ?? "А";
                    ((IDrawingObject)b).Update();
                    k++;
                }
                catch (Exception ex)
                {
                    errors++;
                    Console.Error.WriteLine("base fail: " + ex.Message);
                }
            }
            Console.WriteLine("bases placed: " + k);
        }

        if (root.TryGetProperty("stamp_cells", out var sc))
        {
            try
            {
                var st = FirstSheet(doc)?.Stamp;
                if (st != null)
                {
                    int updated = 0;
                    foreach (var prop in sc.EnumerateObject())
                    {
                        if (!int.TryParse(prop.Name, out int cid))
                        {
                            errors++;
                            Console.Error.WriteLine($"stamp_cells fail: invalid cell id '{prop.Name}'");
                            continue;
                        }
                        var cell = st.Text[cid];
                        if (cell == null)
                        {
                            errors++;
                            Console.Error.WriteLine($"stamp_cells fail: cell {cid} not found");
                            continue;
                        }
                        cell.Str = prop.Value.ValueKind == JsonValueKind.Null
                            ? ""
                            : (prop.Value.ValueKind == JsonValueKind.String ? prop.Value.GetString() ?? "" : prop.Value.ToString());
                        updated++;
                    }
                    st.Update();
                    Console.WriteLine("stamp_cells updated: " + updated);
                }
                else
                {
                    errors++;
                    Console.Error.WriteLine("stamp_cells fail: no stamp on first sheet");
                }
            }
            catch (Exception ex)
            {
                errors++;
                Console.Error.WriteLine("stamp_cells fail: " + ex.Message);
            }
        }

        if (root.TryGetProperty("leaders", out var leads))
        {
            int k = 0;
            foreach (var e in leads.EnumerateArray())
            {
                try
                {
                    var ld = (ILeader)sym.Leaders.Add((DrawingObjectTypeEnum)20);
                    if (ld is IBranchs br)
                    {
                        br.X0 = G(e, "x");
                        br.Y0 = G(e, "y");
                        if (e.TryGetProperty("points", out var lpts))
                        {
                            var flat = new List<double>();
                            foreach (var p in lpts.EnumerateArray())
                            {
                                flat.Add(p[0].GetDouble());
                                flat.Add(p[1].GetDouble());
                            }
                            if (flat.Count == 2) br.AddBranchByPoint(0, flat[0], flat[1]);
                            else if (flat.Count > 2) br.AddBranch(0, flat.ToArray());
                        }
                        else
                        {
                            br.AddBranchByPoint(0, G(e, "x2"), G(e, "y2"));
                        }
                    }
                    if (e.TryGetProperty("shelf", out var shf)) ld.ShelfDirection = (ksShelfDirectionEnum)shf.GetInt32();
                    if (e.TryGetProperty("arrow", out var arw)) ((IBaseLeader)ld).ArrowType = (ksArrowEnum)arw.GetInt32();
                    var text = ld.TextOnShelf;
                    var str = S(e, "text");
                    if (text != null && str != null) text.Str = str;
                    ((IDrawingObject)ld).Update();
                    k++;
                }
                catch (Exception ex)
                {
                    errors++;
                    Console.Error.WriteLine("leader fail: " + ex.Message);
                }
            }
            Console.WriteLine("leaders placed: " + k);
        }

        if (root.TryGetProperty("roughs", out var roughs))
        {
            int k = 0;
            foreach (var e in roughs.EnumerateArray())
            {
                try
                {
                    var r = sym.Roughs.Add();
                    var ro = (IRough)r;
                    var rp = (IRoughParams)r;
                    rp.SignType = (ksRoughSignEnum)(int)G(e, "sign");
                    rp.ProcessingByContour = false;
                    rp.RoughParamText.Str = S(e, "s") ?? "Ra 0,8";
                    rp.ProcessText.Str = "";
                    rp.BaseLengthText.Str = "";
                    rp.TrendText.Str = "";
                    rp.ShelfDirection = ksShelfDirectionEnum.ksLSNone;
                    rp.LeaderLength = 0;
                    rp.LeaderAngle = 0;
                    rp.ArrowType = ksArrowEnum.ksWithoutArrow;
                    rp.ArrowInside = false;
                    ro.BranchX0 = G(e, "x");
                    ro.BranchY0 = G(e, "y");
                    ro.ShelfX = G(e, "x");
                    ro.ShelfY = G(e, "y");
                    if (e.TryGetProperty("angle", out var av))
                    {
                        try { ((dynamic)r).Angle = av.GetDouble(); }
                        catch (Exception ax)
                        {
                            Console.Error.WriteLine("rough angle warn: " + ax.Message.Split('\n')[0]);
                        }
                    }
                    ((IDrawingObject)r).Update();
                    k++;
                }
                catch (Exception ex)
                {
                    errors++;
                    Console.Error.WriteLine("rough fail: " + ex.Message);
                }
            }
            Console.WriteLine("roughs placed: " + k);
        }

        if (root.TryGetProperty("positions", out var positions))
        {
            int k = 0;
            foreach (var e in positions.EnumerateArray())
            {
                try
                {
                    if (!e.TryGetProperty("branches", out var brArr))
                        throw new Exception("position requires 'branches'");
                    var obj = sym.Leaders.Add((DrawingObjectTypeEnum)21);
                    var pl = (IPositionLeader)obj;
                    var br = (IBranchs)obj;
                    br.X0 = G(e, "x");
                    br.Y0 = G(e, "y");
                    pl.Form = ksPositionLederFormEnum.ksPLSingleText;
                    pl.ShelfVisible = true;
                    pl.TextDirection = true;
                    pl.Horizontally = true;
                    pl.ShelfDirection = (ksShelfDirectionEnum)I(e, "shelf", 1);
                    pl.Positions.Str = S(e, "s") ?? "1";
                    pl.UnderPositionText.Str = "";
                    ((IBaseLeader)obj).ArrowType = (ksArrowEnum)I(e, "arrow", 1);
                    int idx = 0;
                    foreach (var p in brArr.EnumerateArray())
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
                catch (Exception ex)
                {
                    errors++;
                    Console.Error.WriteLine("position fail: " + ex.Message);
                }
            }
            Console.WriteLine("positions placed: " + k);
        }

        if (root.TryGetProperty("cutlines", out var cutlines))
        {
            int k = 0;
            foreach (var e in cutlines.EnumerateArray())
            {
                try
                {
                    if (!e.TryGetProperty("pts", out var ptsArr))
                        throw new Exception("cutline requires 'pts'");
                    var obj = sym.CutLines.Add();
                    var cl = (ICutLine)obj;
                    cl.AutoSorted = false;
                    cl.AutoSheet = false;
                    cl.AutoZone = false;
                    cl.AdditionalTextPos = false;
                    var pts = new List<double>();
                    foreach (var p in ptsArr.EnumerateArray())
                    {
                        pts.Add(p[0].GetDouble());
                        pts.Add(p[1].GetDouble());
                    }
                    cl.ArrowPos = e.TryGetProperty("arrowpos", out var ap) && ap.GetBoolean();
                    cl.ArrowType = ksArrowEnum.ksArrow;
                    cl.Text.Str = S(e, "s") ?? "А";
                    cl.AdditionalText.Str = "";
                    cl.Points = pts.ToArray();
                    if (e.TryGetProperty("x1", out var vx1)) cl.X1 = vx1.GetDouble();
                    if (e.TryGetProperty("y1", out var vy1)) cl.Y1 = vy1.GetDouble();
                    if (e.TryGetProperty("x2", out var vx2)) cl.X2 = vx2.GetDouble();
                    if (e.TryGetProperty("y2", out var vy2)) cl.Y2 = vy2.GetDouble();
                    ((IDrawingObject)obj).Update();
                    k++;
                }
                catch (Exception ex)
                {
                    errors++;
                    Console.Error.WriteLine("cutline fail: " + ex.Message);
                }
            }
            Console.WriteLine("cutlines placed: " + k);
        }

        Console.WriteLine(errors > 0 ? $"dims placed: {n} (errors={errors})" : $"dims placed: {n}");
        return errors > 0 ? 1 : 0;
    }

    static ILayoutSheet? FirstSheet(IDrawingDocument doc)
    {
        var ls = doc.LayoutSheets.ItemByNumber[1];
        if (ls != null) return ls;
        foreach (var objSheet in doc.LayoutSheets)
        {
            if (objSheet is ILayoutSheet found) return found;
        }
        return null;
    }
}
