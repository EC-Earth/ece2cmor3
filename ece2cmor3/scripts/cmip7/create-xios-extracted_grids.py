#!/usr/bin/env python3
import argparse
import sys
import netCDF4 as nc
import numpy as np

'''
 Create XIOS3 XML files for extracted variables:
  ./create-xios-extracted_grids.py /hpcperm/gdjk/ece-4-inidata/nemo/domain/
  ./create-xios-extracted_grids.py /hpcperm/gdjk/ece-4-inidata/nemo/domain/ -g T

 find /hpcperm/gdjk/ece-4-inidata/nemo/  -name domain_cfg.nc
 find /hpcperm/nktr/ece4-custom-inidata/ -name domain_cfg.nc


 Further XIOS3 context instructions:

 In scripts/runtime/scriptlib/setup-xios.yml add:
 - base.template:
     src: "xios/extracted-subdomain-domain-def-nemo-{{ model_config.nemo.grid.hres }}.xml.j2"
     dst: "extracted-subdomain-domain-def-nemo.xml"
   when: "{{'nemo' in model_config.components}}"

 - base.template:
     src: "xios/extracted-subdomain-grid-def-nemo.xml.j2"
     dst: "extracted-subdomain-grid-def-nemo.xml"
   when: "{{'nemo' in model_config.components}}"


 In scripts/runtime/templates/xios/iodef.xml.j2 change:
 {%- if 'nemo' in model_config.components %}
   <context id="nemo" src="./context_nemo.xml"/>
   <!-- Extracted subdomain domain & grid definitions -->
   <context id="nemo" src="./extracted-subdomain-domain-def-nemo.xml"/>
   <context id="nemo" src="./extracted-subdomain-grid-def-nemo.xml"/>
 {%- endif %}

'''

orca_grids = [
    "PALEORCA2",
    "ORCA2",
    "ORCA1",
    "eORCA1",
    "eORCA1_ISO",
    "eORCA025",
]

REGIONS = [
    {"tag": "30S_90S", "lat_min": -90.0, "lat_max": -30.0},
    {"tag": "0S_90S",  "lat_min": -90.0, "lat_max": 0.0},
    {"tag": "0N_90N",  "lat_min": 0.0,   "lat_max": 90.0},
]

GRID_META = {
    "T": {"gphi": "gphit", "axis_3d": "deptht"},
    "U": {"gphi": "gphiu", "axis_3d": "depthu"},
    "V": {"gphi": "gphiv", "axis_3d": "depthv"},
    "F": {"gphi": "gphif", "axis_3d": "deptht"},
}


def compute_bounds(nc_file_path: str, grid_type: str, lat_min: float, lat_max: float):
  target_var = GRID_META[grid_type]["gphi"]
  with nc.Dataset(nc_file_path, "r") as ds:
    lat_var_name = target_var if target_var in ds.variables else "nav_lat"
    if lat_var_name not in ds.variables:
      raise KeyError(
          f"Neither '{target_var}' nor 'nav_lat' found in {nc_file_path}"
      )

    lat = ds.variables[lat_var_name][:]
    if lat.ndim == 3:
      lat = lat[0, :, :]

    nj_glo, ni_glo = lat.shape
    # Scan across all i-columns so Northern Hemisphere tripolar lobes are fully included
    matching_rows = np.where(np.any((lat >= lat_min) & (lat <= lat_max), axis=1))[0]

    jbegin = int(matching_rows[0])
    last_j = int(matching_rows[-1])
    nj = last_j - jbegin + 1

    return {
        "ni_glo": int(ni_glo),
        "nj_glo": int(nj_glo),
        "ibegin": 0,
        "ni": int(ni_glo),
        "jbegin": jbegin,
        "nj": nj,
        "first_lat": float(lat[jbegin, 0]),
        "last_lat": float(lat[last_j, 0]),
    }


def render_domain_xml(region_bounds: dict, grids: list) -> str:
  lines = ["  <domain_definition>"]
  for reg in REGIONS:
    tag = reg["tag"]
    lines.append(f"    <!-- {tag} -->")
    if tag == "0N_90N":
      lines.append(
          "    <!-- NOTE (0N_90N tripolar north fold): The northernmost row (j = nj_glo - 1)"
      )
      lines.append(
          "         is a duplicated north-fold halo row. Keep nj as-is to match full grid_*_2D/3D,"
      )
      lines.append(
          "         or reduce nj by 1 (and use *_inner domains) when computing area-integrated fluxes (sum). -->"
      )
    for g in grids:
      b = region_bounds[tag][g]
      lines.append(
          f"    <!-- {g}-grid ({b['ni_glo']}x{b['nj_glo']}): j={b['jbegin']}..{b['jbegin']+b['nj']-1}"
          f" (lat_i0: {b['first_lat']:.4f} N to {b['last_lat']:.4f} N) -->"
      )
      lines.append(f'    <domain id="grid_{g}_{tag}" domain_ref="grid_{g}">')
      lines.append(
          f'      <extract_domain ibegin="{b["ibegin"]}" ni="{b["ni"]}"'
          f' jbegin="{b["jbegin"]}" nj="{b["nj"]}" />'
      )
      lines.append("    </domain>")
    lines.append("")
  lines.append("  </domain_definition>")
  return "\n".join(lines)


def render_grid_xml(grids: list, include_hm: bool = True) -> str:
  lines = ["  <grid_definition>"]
  if include_hm:
    lines.append("    <!-- Global horizontal-mean scalar grid -->")
    lines.append('    <grid id="grid_T_hm">')
    lines.append("      <scalar>")
    lines.append('        <reduce_domain operation="average" />')
    lines.append("      </scalar>")
    lines.append("    </grid>\n\n")

  for reg in REGIONS:
    tag = reg["tag"]
    lines.append(f"    <!-- {tag} regional grids -->")
    for g in grids:
      dom_id = f"grid_{g}_{tag}"
      axis_3d = GRID_META[g]["axis_3d"]
      lines.append(f'    <grid id="grid_{g}_2D_{tag}">')
      lines.append(f'      <domain domain_ref="{dom_id}" />')
      lines.append("    </grid>\n")

      lines.append(f'    <grid id="grid_{g}_3D_{tag}">')
      lines.append(f'      <domain domain_ref="{dom_id}" />')
      lines.append(f'      <axis axis_ref="{axis_3d}" />')
      lines.append("    </grid>\n")

      if include_hm:
        lines.append(f'    <grid id="grid_{g}_hm_{tag}">')
        lines.append("      <scalar>")
        lines.append('        <reduce_domain operation="average" />')
        lines.append("      </scalar>")
        lines.append("    </grid>\n")
    lines.append("")

  lines.append("  </grid_definition>")
  return "\n".join(lines)


def main():
  parser = argparse.ArgumentParser(
      description="Generate split XIOS3 domain_def and grid_def XML files for NEMO regional extractions."
  )
  parser.add_argument(
      "nc_dir", help="Directory containing <ORCA_GRID>/domain_cfg.nc folders"
  )
  parser.add_argument(
      "-g",
      "--grid",
      default="all",
      choices=["T", "U", "V", "F", "all"],
      help="Arakawa C-grid staggering to include (default: all)",
  )
  parser.add_argument(
      "--no-hm",
      action="store_true",
      help="Omit area-mean (hm) reduction grids",
  )

  args = parser.parse_args()
  grids = ["T", "U", "V", "F"] if args.grid == "all" else [args.grid]

  # 1. Write ORCA-resolution-specific domain files
  for orca_grid in orca_grids:
    domain_file = f"{args.nc_dir.rstrip('/')}/{orca_grid}/domain_cfg.nc"
    domain_xml_filename = f"extracted-subdomain-domain-def-nemo-{orca_grid}.xml.j2"
    if orca_grid == 'eORCA025':
     # Overrule for the eORCA025 case, because that is in another location:
     domain_file = f"/hpcperm/nktr/ece4-custom-inidata/nemo/nemo/domain/eORCA025/domain_cfg.nc"

    try:
      region_bounds = {
          reg["tag"]: {
              g: compute_bounds(domain_file, g, reg["lat_min"], reg["lat_max"])
              for g in grids
          }
          for reg in REGIONS
      }
      domain_xml = render_domain_xml(region_bounds, grids)
    except Exception as e:
      print(f"Error processing {orca_grid}: {e}", file=sys.stderr)
      sys.exit(1)

    with open(domain_xml_filename, "w", encoding="utf-8") as f:
      f.write('<?xml version="1.0"?>\n\n')
      f.write(
          f"<!-- XIOS3 NEMO4.2 extracted subdomain domain definitions for {orca_grid} -->\n\n"
      )
      f.write('<context id="nemo">\n\n')
      f.write(domain_xml + "\n\n")
      f.write("</context>\n")

  # 2. Write single resolution-independent grid file
  grid_xml_filename = "extracted-subdomain-grid-def-nemo.xml.j2"
  grid_xml = render_grid_xml(grids, include_hm=not args.no_hm)
  with open(grid_xml_filename, "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0"?>\n\n')
    f.write("<!-- XIOS3 NEMO4.2 resolution-independent extracted subdomain grid definitions -->\n\n")
    f.write('<context id="nemo">\n\n')
    f.write(grid_xml + "\n\n")
    f.write("</context>\n")


if __name__ == "__main__":
  main()
