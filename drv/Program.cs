using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Text.Json;
using Kompas6API5;
using Kompas6Constants;

static class Program
{
    static KompasObject _ko;

    [DllImport("oleaut32.dll", PreserveSig = false)]
    static extern void GetActiveObject(ref Guid rclsid, IntPtr pvReserved,
        [MarshalAs(UnmanagedType.IUnknown)] out object ppunk);

    [DllImport("ole32.dll", PreserveSig = false)]
    static extern void CLSIDFromProgID([MarshalAs(UnmanagedType.LPWStr)] string progId, out Guid clsid);

    static int Main(string[] args)
    {
        if (args.Length < 1)
        {
            Console.Error.WriteLine("usage: drv <script.json>");
            return 2;
        }
        string path = args[0];
        if (!File.Exists(path))
        {
            Console.Error.WriteLine("file not found: " + path);
            return 2;
        }

        using var json = JsonDocument.Parse(File.ReadAllText(path));
        var root = json.RootElement;

        KompasObject ko = Attach();
        if (ko == null)
        {
            Console.Error.WriteLine("no KOMPAS");
            return 3;
        }
        var doc = (ksDocument2D)ko.ActiveDocument2D();
        if (doc == null)
        {
            Console.Error.WriteLine("no active 2D doc");
            return 4;
        }
        _ko = ko;

        int n = 0, err = 0;
        if (root.TryGetProperty("ops", out var ops) && ops.ValueKind == JsonValueKind.Array)
        {
            foreach (var op in ops.EnumerateArray())
            {
                string opType = S(op, "t", "<missing>");
                try
                {
                    Draw(doc, op);
                    n++;
                }
                catch (Exception e)
                {
                    err++;
                    Console.Error.WriteLine("op fail " + opType + ": " + e.Message);
                }
            }
        }
        Console.WriteLine($"ops ok={n} fail={err}");

        if (root.TryGetProperty("save", out var sv) && sv.ValueKind == JsonValueKind.String)
        {
            string savePath = sv.GetString();
            if (!string.IsNullOrWhiteSpace(savePath))
                Console.WriteLine("save " + savePath + " -> " + doc.ksSaveDocument(savePath));
        }
        return err > 0 ? 1 : 0;
    }

    static KompasObject Attach()
    {
        try
        {
            Guid clsid;
            CLSIDFromProgID("KOMPAS.Application.5", out clsid);
            object o;
            GetActiveObject(ref clsid, IntPtr.Zero, out o);
            return (KompasObject)o;
        }
        catch
        {
            try
            {
                var t = Type.GetTypeFromProgID("KOMPAS.Application.5");
                return (KompasObject)Activator.CreateInstance(t);
            }
            catch { return null; }
        }
    }

    static int Style(string s)
    {
        switch (s)
        {
            case "thin": return 2;
            case "axial": return 3;
            case "dash": return 4;
            case "hidden": return -1;
            case "thick": return 7;
            default: return 1;
        }
    }

    static double D(JsonElement op, string k, double def)
        => op.TryGetProperty(k, out var v) ? v.GetDouble() : def;

    static string S(JsonElement op, string k, string def)
        => op.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : def;

    // ksGetTextLength возвращает ширину для высоты по умолчанию (5 мм).
    static double TextLen(ksDocument2D d, string s, double h)
        => string.IsNullOrEmpty(s) ? 0.0 : d.ksGetTextLength(s, 0) * h / 5.0;

    static void Text(ksDocument2D d, double x, double y, double ang, double h, string s, string al, string vb)
    {
        if (al == "c" || al == "r")
        {
            double w = TextLen(d, s, h);
            double shift = al == "c" ? w / 2.0 : w;
            if (Math.Abs(Math.Sin(ang * Math.PI / 180.0)) > 0.5) y += shift;
            else x -= shift;
        }
        if (vb == "m") y -= h / 2.0;
        else if (vb == "t") y -= h;
        d.ksText(x, y, ang, h, 1.0, 0, s);
    }

    static void Draw(ksDocument2D d, JsonElement op)
    {
        string t = S(op, "t", "");
        switch (t)
        {
            case "line":
                d.ksLineSeg(D(op, "x1", 0), D(op, "y1", 0), D(op, "x2", 0), D(op, "y2", 0), Style(S(op, "st", "main")));
                break;
            case "poly":
                {
                    if (!op.TryGetProperty("pts", out var ptsEl))
                        throw new Exception("poly requires 'pts'");
                    var pts = new List<double[]>();
                    foreach (var p in ptsEl.EnumerateArray())
                        pts.Add(new[] { p[0].GetDouble(), p[1].GetDouble() });
                    int st = Style(S(op, "st", "main"));
                    for (int i = 0; i + 1 < pts.Count; i++)
                        d.ksLineSeg(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], st);
                    if (op.TryGetProperty("closed", out var cl) && cl.GetBoolean() && pts.Count > 2)
                        d.ksLineSeg(pts[pts.Count - 1][0], pts[pts.Count - 1][1], pts[0][0], pts[0][1], st);
                    break;
                }
            case "circle":
                d.ksCircle(D(op, "x", 0), D(op, "y", 0), D(op, "r", 0), Style(S(op, "st", "main")));
                break;
            case "arc":
                d.ksArcByAngle(D(op, "x", 0), D(op, "y", 0), D(op, "r", 0), D(op, "a1", 0), D(op, "a2", 0),
                               (short)(op.TryGetProperty("dir", out var dr) ? dr.GetInt32() : 1),
                               Style(S(op, "st", "main")));
                break;
            case "text":
                Text(d, D(op, "x", 0), D(op, "y", 0), D(op, "ang", 0), D(op, "h", 3.5),
                     S(op, "s", ""), S(op, "al", "l"), S(op, "vb", "b"));
                break;
            case "tol":
                {
                    // Комбинированная запись: "Ø45k6" + дробь отклонений в скобках
                    double x = D(op, "x", 0), y = D(op, "y", 0), ang = D(op, "ang", 0), h = D(op, "h", 3.5);
                    string pre = S(op, "pre", "");
                    string es = S(op, "es", ""), ei = S(op, "ei", "");
                    string al = S(op, "al", "l");
                    double ht = h * 0.72;
                    double wp = TextLen(d, pre, h);
                    double wb = TextLen(d, "(", h);
                    double w1 = TextLen(d, es, ht);
                    double w2 = TextLen(d, ei, ht);
                    double wf = Math.Max(w1, w2);
                    double total = wp + (wf > 0 ? wb + wf + wb : 0);
                    if (al == "c") x -= total / 2.0; else if (al == "r") x -= total;
                    double dx = 0, dy = 0;
                    if (Math.Abs(Math.Sin(ang * Math.PI / 180.0)) > 0.5) { dx = 0; dy = 1; } else { dx = 1; dy = 0; }
                    d.ksText(x, y, ang, h, 1.0, 0, pre);
                    if (wf > 0)
                    {
                        double px = x + (dx != 0 ? wp : 0), py = y + (dy != 0 ? wp : 0);
                        d.ksText(px, py, ang, h, 1.0, 0, "(");
                        double fx = px + (dx != 0 ? wb : 0), fy = py + (dy != 0 ? wb : 0);
                        double lx1 = fx, ly1 = fy + (dy != 0 ? 0 : h / 2);
                        double lx2 = fx + (dx != 0 ? wf : 0), ly2 = ly1 + (dy != 0 ? wf : 0);
                        d.ksLineSeg(lx1, ly1, lx2, ly2, 2);
                        d.ksText(fx + (dx != 0 ? (wf - w1) / 2 : 0), fy + (dy != 0 ? (wf - w1) / 2 : 0) + (dy != 0 ? 0 : h / 2 + h * 0.12),
                                 ang, ht, 1.0, 0, es);
                        d.ksText(fx + (dx != 0 ? (wf - w2) / 2 : 0), fy + (dy != 0 ? (wf - w2) / 2 : 0) + (dy != 0 ? 0 : h / 2 - h * 0.12 - ht),
                                 ang, ht, 1.0, 0, ei);
                        double bx = fx + (dx != 0 ? wf : 0), by = fy + (dy != 0 ? wf : 0);
                        d.ksText(bx, by, ang, h, 1.0, 0, ")");
                    }
                    break;
                }
            case "arrow":
                d.ksPointArraw(D(op, "x", 0), D(op, "y", 0), D(op, "ang", 0),
                               (short)(op.TryGetProperty("term", out var tm) ? tm.GetInt32() : 2));
                break;
            case "point":
                d.ksPoint(D(op, "x", 0), D(op, "y", 0),
                          (short)(op.TryGetProperty("ps", out var ps) ? ps.GetInt32() : 1));
                break;

            case "hatch":
                {
                    double x = D(op, "x", 0), y = D(op, "y", 0);
                    int grp = d.ksMakeEncloseContoursEx(0, x, y, true);
                    if (grp == 0) throw new Exception("no closed contour at " + x + "," + y);
                    var hp = (ksHatchParam)_ko.GetParamStruct((short)StructType2DEnum.ko_HatchParam);
                    hp.Init();
                    hp.x = x; hp.y = y;
                    hp.step = D(op, "step", 2.5);
                    hp.ang = D(op, "ang", 45.0);
                    hp.width = D(op, "width", 0.0);
                    hp.style = (int)D(op, "style", 0);
                    hp.sheeting = 0;
                    hp.color = 0;
                    hp.boundaries = grp;
                    int h = d.ksHatchByParam(hp);
                    if (h == 0) throw new Exception("hatch failed at " + x + "," + y);
                    break;
                }

            case "rough":
                {
                    double x = D(op, "x", 0), y = D(op, "y", 0);
                    string text = S(op, "s", "Ra 0,8");
                    var rp = (ksRoughParam)_ko.GetParamStruct((short)StructType2DEnum.ko_RoughParam);
                    var rpar = (ksRoughPar)_ko.GetParamStruct((short)StructType2DEnum.ko_RoughPar);
                    rpar.InitEx(0);
                    rpar.style = 0;
                    rpar.type = (short)D(op, "type", 0);
                    rpar.around = 0;
                    rpar.x = x; rpar.y = y;
                    rpar.ang = D(op, "ang", 0.0);
                    rpar.cText0 = 1;
                    rpar.cText1 = 0; rpar.cText2 = 0; rpar.cText3 = 0;
                    var ta = (ksDynamicArray)rpar.GetpText();
                    var cs = (ksChar255)_ko.GetParamStruct((short)StructType2DEnum.ko_Char255);
                    cs.Init();
                    cs.str = text;
                    ta.ksAddArrayItem(-1, cs);
                    var sh = (ksShelfPar)_ko.GetParamStruct((short)StructType2DEnum.ko_ShelfPar);
                    sh.Init();
                    sh.psh = (int)D(op, "psh", 0);
                    sh.ang = D(op, "shang", 130.0);
                    sh.length = (int)D(op, "shlen", 20.0);
                    rp.SetrPar(rpar);
                    rp.SetshPar(sh);
                    int r = d.ksRough(rp);
                    if (r == 0) throw new Exception("rough failed at " + x + "," + y);
                    break;
                }

            case "cutline":
                {
                    if (!op.TryGetProperty("pts", out var ptsEl))
                        throw new Exception("cutline requires 'pts'");
                    var cp = (ksCutLineParam)_ko.GetParamStruct((short)StructType2DEnum.ko_CutLineParam);
                    cp.Init();
                    cp.style = 0;
                    cp.right = (short)D(op, "right", 0);
                    cp.type = 0;
                    cp.str = S(op, "s", "А");
                    cp.x1 = D(op, "x1", 0); cp.y1 = D(op, "y1", 0);
                    cp.x2 = D(op, "x2", 0); cp.y2 = D(op, "y2", 0);
                    var pts = (ksDynamicArray)_ko.GetDynamicArray(2);
                    foreach (var p in ptsEl.EnumerateArray())
                    {
                        var mp = (ksMathPointParam)_ko.GetParamStruct((short)StructType2DEnum.ko_MathPointParam);
                        mp.Init();
                        mp.x = p[0].GetDouble(); mp.y = p[1].GetDouble();
                        pts.ksAddArrayItem(-1, mp);
                    }
                    cp.SetpMathPoint(pts);
                    int c = d.ksCutLine(cp);
                    if (c == 0) throw new Exception("cutline failed at " + cp.x1 + "," + cp.y1);
                    break;
                }

            case "posleader":
                {
                    if (!op.TryGetProperty("branches", out var brEl))
                        throw new Exception("posleader requires 'branches'");
                    var pp = (ksPosLeaderParam)_ko.GetParamStruct((short)StructType2DEnum.ko_PosLeaderParam);
                    pp.Init();
                    pp.style = 0;
                    pp.x = D(op, "x", 0); pp.y = D(op, "y", 0);
                    pp.arrowType = (short)D(op, "arrow", 1);
                    pp.dirX = (int)D(op, "dirx", 1);
                    pp.dirY = (int)D(op, "diry", 1);
                    var ta = (ksDynamicArray)_ko.GetDynamicArray(1); // CHAR_STR_ARR
                    var cs = (ksChar255)_ko.GetParamStruct((short)StructType2DEnum.ko_Char255);
                    cs.Init();
                    cs.str = S(op, "s", "1");
                    ta.ksAddArrayItem(-1, cs);
                    pp.SetpTextline(ta);
                    var brs = (ksDynamicArray)_ko.GetDynamicArray(7); // POLYLINE_ARR
                    foreach (var br in brEl.EnumerateArray())
                    {
                        var pa = (ksDynamicArray)_ko.GetDynamicArray(2); // POINT_ARR
                        foreach (var p in br.EnumerateArray())
                        {
                            var mp = (ksMathPointParam)_ko.GetParamStruct((short)StructType2DEnum.ko_MathPointParam);
                            mp.Init();
                            mp.x = p[0].GetDouble(); mp.y = p[1].GetDouble();
                            pa.ksAddArrayItem(-1, mp);
                        }
                        brs.ksAddArrayItem(-1, pa);
                    }
                    pp.SetpPolyline(brs);
                    int po = d.ksPositionLeader(pp);
                    if (po == 0) throw new Exception("posleader failed at " + pp.x + "," + pp.y);
                    break;
                }

            default:
                throw new Exception("unknown op " + t);
        }
    }
}
