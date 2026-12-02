import asyncio
from datetime import timedelta

from dotenv import load_dotenv
from vercel import sandbox
from vercel.sandbox import (
    SandboxResources,
    SnapshotSource,
    NetworkPolicy,
)


SNAPSHOT_ID = "snap_gvozvFnO2NGnQTGWtw9xK0QY3TjM"


async def main():
    load_dotenv(".env.local")

    print("Restoring GCC snapshot...")

    async with sandbox.create_sandbox(
        source=SnapshotSource(snapshot_id=SNAPSHOT_ID),
        persistent=False,
        network_policy=NetworkPolicy.deny_all(),
        execution_time_limit=timedelta(minutes=5),
        resources=SandboxResources(vcpus=1, memory=2048),
    ) as box:

        print("Snapshot restored!")

        # Verify GCC exists without installing anything.
        print("Checking GCC...")

        check = await box.run_command(
            "g++",
            ["--version"],
            capture_output=True,
            kill_after=10,
        )

        print(check.stdout.decode(errors="replace"))

        if check.returncode != 0:
            print("GCC verification failed!")
            print(check.stderr.decode(errors="replace"))
            return

        # Create a new C++ program.
        print("Creating C++ test file...")

        await box.fs.write_text(
            "main.cpp",
            """
#include <iostream>
using namespace std;

int main() {
    int a, b;
    cin >> a >> b;
    cout << a + b << endl;
    return 0;
}
"""
        )

        # Compile without installing GCC.
        print("Compiling C++...")

        compile_result = await box.run_command(
            "g++",
            ["main.cpp", "-o", "main"],
            capture_output=True,
            kill_after=30,
        )

        if compile_result.returncode != 0:
            print("Compilation failed!")
            print(compile_result.stderr.decode(errors="replace"))
            return

        print("Compilation successful!")

        # Execute the program.
        print("Running program...")

        run = await box.run_command(
    		"./main",
    		input=b"100 200\n",
   		capture_output=True,
   		kill_after=10,
		)
        print("Exit code:", run.returncode)
        print("Program output:", run.stdout.decode(errors="replace"))

    print("Restored sandbox cleaned up!")


if __name__ == "__main__":
    asyncio.run(main())