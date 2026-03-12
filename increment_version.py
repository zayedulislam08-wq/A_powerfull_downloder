import os
import re

SETUP_FILE = "setup_script.iss"
OUTPUT_PREFIX = "Powerful_Downloader_Setup_v"

def increment_version():
    if not os.path.exists(SETUP_FILE):
        print(f"Error: {SETUP_FILE} not found.")
        return

    with open(SETUP_FILE, 'r', encoding='utf-8') as f:
        content = f.read()

    # Find current version
    match = re.search(r'^AppVersion=(\d+)\.(\d+)\.(\d+)$', content, re.MULTILINE)
    if not match:
        print("Error: Could not find AppVersion in setup_script.iss.")
        # Fallback to appending it if missing? It should be there.
        return

    major = int(match.group(1))
    minor = int(match.group(2))
    patch = int(match.group(3))

    # Increment patch version and keep the output filename unique per build.
    patch += 1
    new_version = f"{major}.{minor}.{patch}"
    new_version_str = f"AppVersion={new_version}"
    new_output_str = f"OutputBaseFilename={OUTPUT_PREFIX}{new_version}"

    # Replace in content
    new_content = re.sub(r'^AppVersion=\d+\.\d+\.\d+$', new_version_str, content, flags=re.MULTILINE)
    if re.search(r'^OutputBaseFilename=.*$', new_content, re.MULTILINE):
        new_content = re.sub(r'^OutputBaseFilename=.*$', new_output_str, new_content, flags=re.MULTILINE)
    else:
        new_content = new_content.replace(new_version_str, f"{new_version_str}\n{new_output_str}", 1)

    with open(SETUP_FILE, 'w', encoding='utf-8') as f:
        f.write(new_content)

    print(f"Version incremented to: {new_version}")
    print(f"Installer filename set to: {OUTPUT_PREFIX}{new_version}.exe")

if __name__ == "__main__":
    increment_version()
