using System;

static class P
{
    static int Main(string[] args)
    {
        if (args.Length >= 2 && args[0] == "dims")
            return DimsBuilder.Run(args[1]);
        Console.Error.WriteLine("usage: apidrv dims <json>");
        return 2;
    }
}
