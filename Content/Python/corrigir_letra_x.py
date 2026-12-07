"""Reimport only caption images that contain the corrected lowercase x."""
import json
from pathlib import Path
import unreal as u
from legendas_padrao import DEST, RESOURCES

entries=json.loads((RESOURCES/'manifesto.json').read_text(encoding='utf-8-sig'))
tasks=[]
for entry in entries:
    if 'x' not in entry['text']:
        continue
    task=u.AssetImportTask()
    task.filename=str(RESOURCES/(entry['name']+'.png'))
    task.destination_path=DEST
    task.destination_name=entry['name']
    task.factory=u.TextureFactory()
    task.automated=True
    task.replace_existing=True
    task.save=True
    tasks.append(task)
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()),'LetraXCorrigida.txt').write_text(str(len(tasks)),encoding='utf-8')
u.log('Letra x: '+str(len(tasks))+' imagens de legenda atualizadas.')
