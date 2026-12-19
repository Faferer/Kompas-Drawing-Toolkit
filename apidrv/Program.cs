using System;
using Kompas6API5;
using KompasAPI7;
using Kompas6Constants;

static class P
{
    static void Main(string[] args)
    {
        if (args.Length >= 2 && args[0] == "dims")
        {
            DimsBuilder.Run(args[1]);
            return;
        }
        Console.Error.WriteLine("usage: apidrv dims <json>");
        Environment.Exit(2);
    }
}
