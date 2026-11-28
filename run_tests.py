import subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parent
for cwd,command in [(root,[sys.executable,'-m','unittest','discover','-s','tests','-v']),(root/'runtime',[sys.executable,'-m','unittest','discover','-s','tests','-v']),(root/'episode',[sys.executable,'-m','unittest','discover','-s','tests','-v'])]:
    print('RUNNING',cwd,flush=True)
    subprocess.run(command,cwd=cwd,check=True)
print('All three suites completed.')
