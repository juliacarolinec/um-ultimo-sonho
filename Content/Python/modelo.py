import unreal as u
from pathlib import Path
import json
out=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
t=u.AssetExportTask()
t.object=u.load_asset('/Game/CasaAtual/Dialogos/Quarto_Comoda_0')
t.filename=str(out/'LegendaJuliaOriginal.tga')
t.automated=True
t.prompt=False
u.Exporter.run_asset_export_task(t)
s=u.load_asset('/Game/CasaAtual/Dialogos/Balao_Quarto_Comoda_0')
(out/'LegendaJuliaModelo.json').write_text(json.dumps({p:str(s.get_editor_property(p)) for p in ('source_dimension','source_uv','pixels_per_unreal_unit','pivot_mode','custom_pivot_point')}))
