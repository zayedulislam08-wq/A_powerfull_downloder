import sys
import subprocess

def run_build():
    print("Starting build diagnostic...")
    try:
        # Run pyinstaller and capture output
        process = subprocess.Popen(
            [r"venv\Scripts\pyinstaller.exe", "--clean", "-y", "app.spec"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        
        with open("build_diagnostic_log.txt", "w") as log_file:
            for line in iter(process.stdout.readline, ''):
                print(line, end='')  # Print to console
                log_file.write(line) # Print to file
                log_file.flush()
                
        process.stdout.close()
        return_code = process.wait()
        
        with open("build_diagnostic_log.txt", "a") as log_file:
            log_file.write(f"\nProcess finished with exit code {return_code}\n")
            
        print(f"Build finished with code: {return_code}")
        
    except Exception as e:
        print(f"Error running build: {e}")
        with open("build_diagnostic_log.txt", "a") as log_file:
            log_file.write(f"\nError running build: {e}\n")

if __name__ == "__main__":
    run_build()
