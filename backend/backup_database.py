import os
import sys
from .database import backup_database, DEFAULT_DB_PATH

def main():
    print(f"[*] Starting hot database backup for: {DEFAULT_DB_PATH}")
    if not os.path.exists(DEFAULT_DB_PATH):
        print(f"[-] Database file does not exist yet at {DEFAULT_DB_PATH}")
        sys.exit(1)
        
    backup_file = backup_database()
    size_bytes = os.path.getsize(backup_file)
    print(f"[+] Backup successfully completed!")
    print(f"    Target: {backup_file}")
    print(f"    Size:   {size_bytes / 1024:.2f} KB")

if __name__ == "__main__":
    main()
