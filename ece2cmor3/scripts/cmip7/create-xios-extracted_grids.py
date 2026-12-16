#!/usr/bin/env python3
import argparse
import sys
import netCDF4 as nc
import numpy as np

'''
 Print full XIOS3 XML blocks for T, U, V, F to terminal:
  ./create-xios-extracted_grids.py /hpcperm/gdjk/ece-4-inidata/nemo/domain/
  ./create-xios-extracted_grids.py /hpcperm/gdjk/ece-4-inidata/nemo/domain/ -g T

 find /hpcperm/gdjk/ece-4-inidata/nemo/ -name domain_cfg.nc
  /hpcperm/gdjk/ece-4-inidata/nemo/domain/eORCA1/domain_cfg.nc
  /hpcperm/gdjk/ece-4-inidata/nemo/domain/eORCA1_ISO/domain_cfg.nc
  /hpcperm/gdjk/ece-4-inidata/nemo/domain/ORCA2/domain_cfg.nc
  /hpcperm/gdjk/ece-4-inidata/nemo/domain/PALEORCA2/domain_cfg.nc
  /hpcperm/gdjk/ece-4-inidata/nemo/domain/ORCA1/domain_cfg.nc
  /hpcperm/gdjk/ece-4-inidata/nemo/domain/eORCA025/domain_cfg.nc

 Ice Shelf Ocean (ISO): The sub-ice-shelf cavities are left open as active ocean grid cells, allowing NEMO to explicitly
 simulate ocean circulation, heat transport, and basal melting underneath floating Antarctic ice shelves.

'''

orca_grids = ['PALEORCA2' , \
              'ORCA2'     , \
              'ORCA1'     , \
              'eORCA1'    , \
              'eORCA1_ISO'  \
#             'eORCA025'    \
             ]

GRID_META = {
    "T": {"gphi": "gphit", "axis_3d": "deptht"},
    "U": {"gphi": "gphiu", "axis_3d": "depthu"},
    "V": {"gphi": "gphiv", "axis_3d": "depthv"},
    "F": {"gphi": "gphif", "axis_3d": "deptht"},
}


def compute_bounds(nc_file_path: str, grid_type: str, lat_limit: float):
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
    south_j_indices = np.where(lat[:, 0] <= lat_limit)[0]

    jbegin = int(south_j_indices[0])
    last_j = int(south_j_indices[-1])
    nj = last_j - jbegin + 1

    return {
        "ni_glo": int(ni_glo),
        "nj_glo": int(nj_glo),
        "ibegin": 0,
        "ni": int(ni_glo),
        "jbegin": jbegin,
        "nj": nj,
        "last_lat": float(lat[last_j, 0]),
        "next_lat": float(lat[last_j + 1, 0]),
    }


def render_xios_xml(
    orca_grid, bounds_by_grid: dict, region_tag: str = "30S_90S", include_hm: bool = True
) -> str:
  lines = [
      f"  <!-- {region_tag} -->\n",
      "  <domain_definition>",
  ]

  for g, b in bounds_by_grid.items():
    lines.append(
        f"    <!-- {g}-grid: global ({b['ni_glo']}x{b['nj_glo']}), cutoff"
        f" {b['last_lat']:.4f} N / {b['next_lat']:.4f} N -->"
       #f" {b['last_lat']:.4f}°N / {b['next_lat']:.4f}°N -->"
    )
   #extracted_domain_id = f"grid_{g}_{region_tag}_{orca_grid}"
    extracted_domain_id = f"grid_{g}_{region_tag}"
    lines.append(f'    <domain id="{extracted_domain_id}" domain_ref="grid_{g}">')
    lines.append(
        f'      <extract_domain ibegin="{b["ibegin"]}" ni="{b["ni"]}"'
        f' jbegin="{b["jbegin"]}" nj="{b["nj"]}" />'
    )
    lines.append("    </domain>")
  lines.append("  </domain_definition>\n")

 #if include_hm:
 #  lines.append("  <scalar_definition>")
 #  lines.append(f'    <scalar id="scalar_glb" />')
 #  lines.append(f'    <scalar id="scalar_{region_tag}" />')
 #  lines.append("  </scalar_definition>\n")

  lines.append("  <grid_definition>")
  lines.append(f'    <!-- Global horizontal-mean scalar grid -->')
  lines.append(f'    <grid id="grid_T_hm">')
 #lines.append(f'      <scalar scalar_ref="scalar_glb">')
  lines.append(f'      <scalar>')
  lines.append(f'        <reduce_domain operation="average" />')
  lines.append(f'      </scalar>')
  lines.append( "    </grid>")
  for g in bounds_by_grid:
   #extracted_domain_id = f"grid_{g}_{region_tag}_{orca_grid}"
    extracted_domain_id = f"grid_{g}_{region_tag}"
    axis_3d = GRID_META[g]["axis_3d"]
    lines.append(f'    <!-- {g}-grid 2D and 3D regional grids -->')
    lines.append(f'    <grid id="grid_{g}_2D_{region_tag}">')
    lines.append(f'      <domain domain_ref="{extracted_domain_id}" />')
    lines.append("    </grid>")

    lines.append(f'    <grid id="grid_{g}_3D_{region_tag}">')
    lines.append(f'      <domain domain_ref="{extracted_domain_id}" />')
    lines.append(f'      <axis axis_ref="{axis_3d}" />')
    lines.append("    </grid>")

    if include_hm:
      lines.append(f'    <grid id="grid_{g}_hm_{region_tag}">')
     #lines.append(f'      <scalar scalar_ref="scalar_{region_tag}">')
      lines.append(f'      <scalar>')
      lines.append(
#         f'        <reduce_domain domain_ref="{extracted_domain_id}"'
          f'        <reduce_domain'
          ' operation="average" />'
      )
      lines.append("      </scalar>")
      lines.append("    </grid>")
  lines.append("  </grid_definition>")

  return "\n".join(lines)


def main():
  parser = argparse.ArgumentParser(
      description=(
          "Generate XIOS3 domain_def and grid_def XML blocks for NEMO 30S-90S"
          " extractions."
      )
  )
  parser.add_argument(
      "nc_file", help="Path to domain_cfg.nc or a NEMO grid output NetCDF file"
  )
  parser.add_argument(
      "-g",
      "--grid",
      default="all",
      choices=["T", "U", "V", "F", "all"],
      help="Arakawa C-grid staggering to include (default: all)",
  )
  parser.add_argument(
      "--lat",
      type=float,
      default=-30.0,
      help="Northern latitude cutoff in degrees North (default: -30.0)",
  )
  parser.add_argument(
      "--tag",
      default="30S_90S",
      help="Region suffix for XML IDs (default: 30S_90S)",
  )
  parser.add_argument(
      "--no-hm",
      action="store_true",
      help="Omit scalar_definition and area-mean (hm) reduction grids",
  )

  args = parser.parse_args()
  grids = ["T", "U", "V", "F"] if args.grid == "all" else [args.grid]

  for orca_grid in orca_grids:
   domain_file_name = args.nc_file + '/' + orca_grid + '/domain_cfg.nc'
   domain_file_name = domain_file_name.replace('//', '/')

   xml_file_filename = 'extracted-subdomain-def-nemo-{}.xml.j2'.format(orca_grid)
   with open(xml_file_filename, 'w', encoding="utf-8") as xml_file:
    xml_file.write('<?xml version="1.0"?>\n\n')
    xml_file.write('<!-- XIOS3 NEMO4.2 extracted subdomain definitions for {}-->\n\n'.format(orca_grid))
    xml_file.write('<context id="nemo">\n\n')

    try:
      bounds_by_grid = {
          g: compute_bounds(domain_file_name, g, args.lat) for g in grids
      }
      xml_output = render_xios_xml(
          orca_grid, bounds_by_grid, region_tag=args.tag, include_hm=not args.no_hm
      )
    except Exception as e:
      print(f"Error: {e}", file=sys.stderr)
      sys.exit(1)

    xml_file.write(xml_output + "\n")
    xml_file.write('\n</context>\n')


if __name__ == "__main__":
  main()
