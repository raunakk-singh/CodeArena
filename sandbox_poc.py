import asyncio
import io
from datetime import timedelta

from dotenv import load_dotenv
from vercel import sandbox
from vercel.sandbox import SandboxResources


async def main():
    load_dotenv(".env.local")

    print("Creating sandbox...")

    async with sandbox.create_sandbox(
        persistent=False,
        execution_time_limit=timedelta(minutes=5),
        resources=SandboxResources(vcpus=1, memory=2048),
	destroy=False,
    ) as box:

        print("Sandbox created!")

        # Step 1: Update package lists
        print("Updating package lists...")

        update = await box.run_command(
            "sudo",
            ["apt-get", "update", "-qq"],
            stdout=io.BytesIO(),
            stderr=io.BytesIO(),
            kill_after=120,
        )

        if update.returncode != 0:
            print("Package update failed:", update.returncode)
            return

        # Step 2: Install GCC
        print("Installing GCC...")

        install = await box.run_command(
            "sudo",
            ["apt-get", "install", "-y", "g++"],
            stdout=io.BytesIO(),
            stderr=io.BytesIO(),
            kill_after=180,
        )

        if install.returncode != 0:
            print("GCC installation failed:", install.returncode)
            return

        # Step 3: Verify GCC
        print("Checking GCC...")

        check = await box.run_command(
            "g++",
            ["--version"],
            capture_output=True,
            kill_after=10,
        )

        print("GCC version:")
        print(check.stdout.decode(errors="replace"))

        if check.returncode != 0:
            print("GCC installation failed:")
            print(check.stderr.decode(errors="replace"))
            return

        # Step 4: Create a C++ test program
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

        # Step 5: Compile the program
        print("Compiling C++...")

        compile_result = await box.run_command(
            "g++",
            ["main.cpp", "-o", "main"],
            capture_output=True,
            kill_after=30,
        )

        if compile_result.returncode != 0:
            print("Compilation failed:")
            print(compile_result.stderr.decode(errors="replace"))
            return

        print("Compilation successful!")

        # Step 6: Run the program
        print("Running program...")

        run = await box.run_command(
            "bash",
            ["-c", "echo '10 20' | ./main"],
            capture_output=True,
            kill_after=10,
        )

        print("Exit code:", run.returncode)
        print("Program output:", run.stdout.decode(errors="replace"))

        if run.returncode != 0:
            print("C++ execution failed.")
            return

        # Step 7: Create a reusable GCC snapshot
        print("Creating GCC snapshot...")

        snapshot = await box.snapshot(
            expiration=timedelta(days=7)
        )

        print("Snapshot created successfully!")
        print("Snapshot ID:", snapshot.id)

        print("Destroying source sandbox while preserving snapshot...")

        await box.destroy(delete_orphan_snapshots=False)

        print("Source sandbox destroyed. Snapshot should be preserved.")

    print("Sandbox cleaned up!")


if __name__ == "__main__":
    asyncio.run(main())