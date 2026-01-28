
import os
import urllib.request
import zipfile
import shutil
import sys

def install_poppler():
    url = "https://github.com/oschwartz10612/poppler-windows/releases/download/v24.02.0-0/Release-24.02.0-0.zip"
    zip_path = "poppler.zip"
    extract_dir = "temp_poppler"
    final_dir = "poppler"

    print(f"Downloading Poppler from {url}...")
    try:
        # Use a user agent just in case
        opener = urllib.request.build_opener()
        opener.addheaders = [('User-agent', 'Mozilla/5.0')]
        urllib.request.install_opener(opener)
        urllib.request.urlretrieve(url, zip_path)
    except Exception as e:
        print(f"Failed to download: {e}")
        return False

    print("Extracting...")
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_dir)

    # Move the inner folder to 'poppler'
    # The zip usually contains a folder like "poppler-24.02.0"
    # We want to find the folder that contains 'bin' or 'Library'
    found = False
    for root, dirs, files in os.walk(extract_dir):
        if 'bin' in dirs:
            # Check if this bin has pdftoppm.exe
            if os.path.exists(os.path.join(root, 'bin', 'pdftoppm.exe')):
                # Move this root to final_dir
                print(f"Found binaries in {root}")
                if os.path.exists(final_dir):
                    shutil.rmtree(final_dir)
                shutil.move(root, final_dir)
                found = True
                break
        # Some versions have Library/bin structure
        if 'Library' in dirs:
             print(f"Found Library in {root}")
             if os.path.exists(final_dir):
                    shutil.rmtree(final_dir)
             shutil.move(root, final_dir)
             found = True
             break

    # Cleanup
    if os.path.exists(zip_path):
        os.remove(zip_path)
    if os.path.exists(extract_dir):
        shutil.rmtree(extract_dir)

    if found:
        print("Poppler installed successfully to ./poppler")
        return True
    else:
        print("Could not locate Poppler binaries in the downloaded zip.")
        return False

if __name__ == "__main__":
    install_poppler()
