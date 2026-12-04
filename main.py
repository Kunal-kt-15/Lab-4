"""Lab 4 - Semantic Kernel service wrapper with function chains.

Examples
--------
python main.py                                   # run both chains on data/students.csv
python main.py --chain full_report --input data/students_small.csv
python main.py --function DataPlugin.load_data --input data/students_small.csv
python main.py --list
"""
import argparse
import asyncio

from service_wrapper import CHAINS, SemanticKernelService


async def run(args: argparse.Namespace) -> int:
    service = SemanticKernelService()

    if args.list:
        print("Registered plugins/functions:")
        for plugin, funcs in service.list_functions().items():
            print(f"  {plugin}: {', '.join(funcs)}")
        print("\nChains:")
        for name, steps in CHAINS.items():
            print(f"  {name}: " + " -> ".join(f for _, f in steps))
        return 0

    if args.function:
        # Run one function on its own (individual testing)
        try:
            plugin, function = args.function.split(".")
            kwargs = {"path": args.input} if function == "load_data" else {"data": open(args.input, encoding="utf-8").read()}
            output = await service.run_function(plugin, function, **kwargs)
            print(output[:2000])
        except Exception as exc:
            print(f"[ERROR] {type(exc.__cause__ or exc).__name__}: {exc.__cause__ or exc}")
            return 1
        return 0

    chains = [args.chain] if args.chain else list(CHAINS)
    exit_code = 0
    for name in chains:
        res = await service.run_chain(name, args.input)
        if res.success:
            print("\n--- Cleaning log ---")
            for line in service.cleaning_log():
                print("  *", line)
            print("\n--- Final output ---")
            print(res.final_output)
        else:
            exit_code = 1
    return exit_code


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Semantic Kernel function-chain demo")
    p.add_argument("--chain", choices=list(CHAINS), help="chain to run (default: all)")
    p.add_argument("--input", default="data/students.csv", help="input CSV (or JSON file with --function)")
    p.add_argument("--function", help="run a single function, e.g. DataPlugin.load_data")
    p.add_argument("--list", action="store_true", help="list plugins, functions and chains")
    return p.parse_args()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(parse_args())))
