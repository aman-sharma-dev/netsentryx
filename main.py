import asyncio
import argparse
from src.main import NetSentryx

async def run():
    parser = argparse.ArgumentParser(description="NetSentryx PRO")
    parser.add_argument("--simulate", action="store_true")
    args = parser.parse_args()

    system = NetSentryx(simulate=args.simulate)
    try:
        await system.start()
    except KeyboardInterrupt:
        system.stop()

if __name__ == "__main__":
    asyncio.run(run())
