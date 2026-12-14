"""Execute the notebook locally, reject failed or incomplete runs, then save."""
from pathlib import Path
import os
import sys

import nbformat
from nbclient import NotebookClient

root = Path(__file__).resolve().parent
path = root/'model_training.ipynb'
if __name__ == '__main__':
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 or higher required")
    # Populate the local font cache once, before executing any notebook cell.
    import matplotlib.font_manager
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    notebook = nbformat.read(path,as_version=4)
    for cell in notebook.cells:
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
    NotebookClient(notebook,kernel_name='python3',timeout=120,record_timing=False).execute(cwd=str(root))
    nbformat.validate(notebook)
    outputs = [o for c in notebook.cells for o in c.get('outputs',[])]
    if any(o.get('name')=='stderr' or o.output_type=='error' for o in outputs):
        raise RuntimeError([o.get('text','') for o in outputs if o.get('name')=='stderr'])
    if sum('image/png' in o.get('data',{}) for o in outputs)!=4:
        raise RuntimeError('Expected four figures')
    notebook.metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}}
    nbformat.write(notebook,path)
    print('Executed all cells and regenerated four figures.')
