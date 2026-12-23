#!/usr/bin/env python3
"""

 Creating the various file_def files for XIOS for ECE4 and the .ins file for LPJG in ECE4
 based on an XML CMIP7 data request file.

 For instance this CMIP7 XML data request file can be generated for the esm-hist experiment by:
  ./cmip7-request.py -a -e esm-hist -p high v1.2.2.6

 Call example:
  ./genecec-cmip7-file_def-files.py config-genecec-cmip7-file_def > genecec-cmip7-file_def-files.log

 Note in XIOS3 the attributes are stricktly checked whether they belong to the file or field tag:
  ecearth4-fork/sources/xios-3.0/src/interface/python/xios/ofile_attr.py
  ecearth4-fork/sources/xios-3.0/src/interface/python/xios/ofield_attr.py
 Non pre defined attributes are (unfortunately) not allowed anylonger. But via the variable tag
 inside the file or field tag non-XIOS3 attributes can be parsed into the netcdf file.

"""
import sys
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from os.path import expanduser

from list_dict_nemo import nemo_dict
from list_dict_oifs import oifs_dict
from list_dict_m7   import m7_dict

error_message   = '\n \033[91m' + 'Error:'   + '\033[0m'        # Red    error   message
warning_message = '\n \033[93m' + 'Warning:' + '\033[0m'        # Yellow warning message


def print_message_list(message_list):
    if len(message_list) > 0:
     for message in message_list:
      print(message)
     print()
    return


def root_of_xml_file(xml_file_name, file_description, verbose=False):
    if os.path.isfile(xml_file_name) == False:
     print(' The file {} does not exist.'.format(xml_file_name))
     sys.exit(' Stop in: {}'.format(sys.argv[0]))
    # Split in path pf[0] & file pf[1]:
    pf = os.path.split(xml_file_name)
    if verbose: print(' Reading the {} file: {}'.format(file_description, pf[1]))
    # Load the xml file:
    tree_xml_file = ET.parse(xml_file_name)
    return tree_xml_file.getroot()


def write_xml_file_opening(xml_file_filename, component):
    Path(xml_file_filename).parent.mkdir(parents=True, exist_ok=True) # Ensure the dir and subdirs are created
    xml_file = open(xml_file_filename, 'w')
    xml_file.write('<?xml version="1.0"?>\n\n')

    name_attrib        = 'name="output/{}/{{{{experiment.id}}}}"'.format(component)
    compression_attrib = 'compression_level="1"'
   #compression_attrib = 'compression_level="{{{{model_config.xios.compression_level}}}}"'
    sync_freq_attrib   = 'sync_freq="1mo"'
    type_attrib        = 'type="one_file"'
    min_digits_attrib  = 'min_digits="4"'
    format_attrib      = 'format="netcdf4"'
    par_access_attrib  = 'par_access="collective"'
    convention_attrib  = 'convention_str="CF-1.11 CMIP-7.0"'
    uuid_attibs        = 'uuid_name="tracking_id" uuid_format="hdl:21.14107/%uuid%"'
   #xml_file.write('<file_definition name="output/{}/{{{{experiment.id}}}}" compression_level="1" sync_freq="1mo" type="one_file" min_digits="4" format="netcdf4" par_access="collective">\n'.format(component))
    xml_file.write('<file_definition {} {} {} {} {} {} {} {} {}>\n'.format(name_attrib        , \
                                                                           compression_attrib , \
                                                                           sync_freq_attrib   , \
                                                                           type_attrib        , \
                                                                           min_digits_attrib  , \
                                                                           format_attrib      , \
                                                                           par_access_attrib  , \
                                                                           convention_attrib  , \
                                                                           uuid_attibs        , \
                                                                          ))
    return xml_file


def write_xml_variable(xml_file, attribute_name, attribute_value):
   #xml_file.write('       <variable name={:25}> {:<25} </variable>\n'.format('"' + attribute_name + '"', attribute_value))
    xml_file.write('       <variable name={:25}>{}</variable>\n'.format('"' + attribute_name + '"', attribute_value))



def build_cmip7_timestamp_jinja(frequency: str, branding_suffix: str = "", subhr_minutes: int = 30) -> str:
    """
    Returns the CMIP7 filename timestamp suffix (including leading '_')
    as a pure Jinja string compatible with EC-Earth4 'se' (both 1-month
    test legs and 1-year production legs), or '' for fixed ('fx') fields.
    """
    if frequency == "fx":
        return ""

    is_point = frequency.endswith("Pt") or branding_suffix.startswith("ti-pt")

    es = "experiment.schedule.leg.start"
    ee = "experiment.schedule.leg.end"

    # Inclusive end year, month, and day (handles Jan 1 -> Feb 1 and Jan 1 -> Jan 1 next year)
    end_y = "{{{{{ee}.year - 1 if ({ee}.month == 1 and {ee}.day == 1) else {ee}.year}}}}".format(ee=ee)
    end_m_int = "(12 if {ee}.month == 1 else {ee}.month - 1)".format(ee=ee)
    end_m = "{{{{'%02d' % {end_m_int}}}}}".format(end_m_int=end_m_int)
    end_d = (
        "{{{{31 if {end_m_int} in [1, 3, 5, 7, 8, 10, 12] else "
        "(30 if {end_m_int} in [4, 6, 9, 11] else "
        "(29 if ({ee}.year % 4 == 0 and ({ee}.year % 100 != 0 or {ee}.year % 400 == 0)) else 28))}}}}".format(
            end_m_int=end_m_int, ee=ee
        )
    )

    start_y = "{{{{{es}.strftime('%Y')}}}}".format(es=es)
    start_ym = "{{{{{es}.strftime('%Y%m')}}}}".format(es=es)
    start_ymd = "{{{{{es}.strftime('%Y%m%d')}}}}".format(es=es)
    end_ym = "{}{}".format(end_y, end_m)
    end_ymd = "{}{}{}".format(end_y, end_m, end_d)

    # Annual, Monthly, Climatology (monC), and Daily
    if frequency in ("yr", "yrPt", "dec"):
        return "_{}-{}".format(start_y, end_y)
    if frequency in ("mon", "monPt", "monC"):
        return "_{}-{}".format(start_ym, end_ym)
    if frequency in ("day", "dayPt"):
        return "_{}-{}".format(start_ymd, end_ymd)

    # Hourly (6hr, 3hr, 1hr): time-mean midpoints vs. instantaneous (Pt) bounds
    if frequency in ("6hr", "6hrPt"):
        if is_point:
            return "_{}0000-{}1800".format(start_ymd, end_ymd)
        return "_{}0300-{}2100".format(start_ymd, end_ymd)

    if frequency in ("3hr", "3hrPt"):
        if is_point:
            return "_{}0000-{}2100".format(start_ymd, end_ymd)
        return "_{}0130-{}2230".format(start_ymd, end_ymd)

    if frequency in ("1hr", "1hrPt"):
        if is_point:
            return "_{}0000-{}2300".format(start_ymd, end_ymd)
        return "_{}0030-{}2330".format(start_ymd, end_ymd)

    # Sub-hourly (subhr / subhrPt): derives HHMM offsets from subhr_minutes
    if frequency in ("subhr", "subhrPt"):
        if is_point:
            end_total_min = 24 * 60 - subhr_minutes
            end_hhmm = "{:02d}{:02d}".format(end_total_min // 60, end_total_min % 60)
            return "_{}0000-{}{}".format(start_ymd, end_ymd, end_hhmm)
        start_mid_min = subhr_minutes // 2
        end_mid_min = 24 * 60 - (subhr_minutes // 2)
        start_hhmm = "{:02d}{:02d}".format(start_mid_min // 60, start_mid_min % 60)
        end_hhmm = "{:02d}{:02d}".format(end_mid_min // 60, end_mid_min % 60)
        return "_{}{}-{}{}".format(start_ymd, start_hhmm, end_ymd, end_hhmm)

    raise ValueError("Unsupported CMIP7 frequency: {}".format(frequency))



def write_non_xios_attributes(xml_file, frequency, region, grid, realm):
    # Write global attributes via XIOS3 variables in XIOS3 variable_groups:
    xml_file.write('      <variable_group type="string">\n')

    # Define some frequently used metadata vrariables:
    mip_era              = 'CMIP7'
    drs_specs            = 'MIP-DRS7'
    activity_id          = 'CMIP'
    institution_id       = 'EC-Earth-Consortium'
    source_id            = 'EC-Earth4-ESM'
    nominal_resolution   = '100 km'                                # resolution dependent, currently matching eORCA1 & T255
    experiment_id        = 'esm-piControl'                         # From yml varies per experiment
    realization_index    = 'r1'
    initialization_index = 'i1'
    physics_index        = 'p1'
    forcing_index        = 'f1'
    variant_label        = realization_index + initialization_index + physics_index + forcing_index
   #realization_index    =  '{{experiment.realization_index}}'   ) # From yml
   #initialization_index =  '{{experiment.initialization_index}}') # From yml
   #physics_index        =  '{{experiment.physics_index}}'       ) # From yml
   #forcing_index        =  '{{experiment.forcing_index}}'       ) # From yml
    version_date         = 'v20270101'                             # vYYYYMMDD
    variable_id          = 'VARPLACEHOLDER'                        # Has to be set per variable
    branding_suffix      = 'B_SPLACEHOLDER'                        # Has to be set per variable

    cmip7_compound_name = 'var' # Has to be set per variable
    timestamp = build_cmip7_timestamp_jinja(frequency, branding_suffix)
   #timestamp = build_cmip7_timestamp_jinja(frequency, branding_suffix, subhr_minutes)

    # A block of equal attribute values across all CMIP7 data:
   #write_xml_variable(xml_file, 'Conventions'          , 'CF-1.11 CMIP-7.0'     ) # Covered in file_definition tag
   #write_xml_variable(xml_file, 'tracking_prefix'      , 'hdl:21.14107'         ) # Covered by uuid attributes
    write_xml_variable(xml_file, 'mip_era'              , mip_era                )
    write_xml_variable(xml_file, 'drs_specs'            , drs_specs              )
    write_xml_variable(xml_file, 'license_id'           , 'CC-BY-4.0'            )
    write_xml_variable(xml_file, 'calendar'             , 'proleptic_gregorian'  )

    # A block of equal attribute values across all CMIP7 ECE4 data:
    write_xml_variable(xml_file, 'activity_id'          , activity_id            )
    write_xml_variable(xml_file, 'institution_id'       , institution_id         )

    # A block of attribute setting the code versions of ECE4 & genecec:
    write_xml_variable(xml_file, 'model_version'        , 'EC-Earth4 v4.1.12'    ) # Needs to be provide from yml or autodetect
    write_xml_variable(xml_file, 'genecec_version'      , 'v2.6'                 ) # Needs to be provide from yml or autodetect

    # A block of equal attribute values across all CMIP7 ECE4 data of one specific ECE4 configuration:
    write_xml_variable(xml_file, 'source_id'            , source_id              )
    write_xml_variable(xml_file, 'nominal_resolution'   , nominal_resolution     )
   #title_content = 'title="EC-Earth4-ESM output prepared for CMIP7"'
    write_xml_variable(xml_file, 'title'                , '{} output prepared for CMIP7'.format(source_id))

    write_xml_variable(xml_file, 'experiment_id'        , experiment_id          ) # From yml

    write_xml_variable(xml_file, 'realization_index'    , realization_index      )
    write_xml_variable(xml_file, 'initialization_index' , initialization_index   )
    write_xml_variable(xml_file, 'physics_index'        , physics_index          )
    write_xml_variable(xml_file, 'forcing_index'        , forcing_index          )

    # A block setting the global CMIP7 branch attribute values:
    write_xml_variable(xml_file, 'branch_method'        , 'standard'             )

    # A block setting the global CMIP7 parent attribute values:
    write_xml_variable(xml_file, 'parent_source_id'     , 'EC-Earth4-ESM'        ) # Usual, but could be different
    write_xml_variable(xml_file, 'parent_mip_era'       , 'CMIP7'                ) # Always equal
    write_xml_variable(xml_file, 'parent_time_units'    , 'days since 1850-01-01') # Always equal most likely
    write_xml_variable(xml_file, 'parent_activity_id'   , 'CMIP'                 ) # Always equal
    write_xml_variable(xml_file, 'parent_experiment_id' , 'esm-piControl-spinup' ) # Needs to be provide from yml
    write_xml_variable(xml_file, 'parent_variant_label' , 'r1i1p1f1'             ) # Needs to be provide from yml

    # Equal per file:
    grid_label = 'g114' # For now a placeholder, this needs a mapping function for all ECE4 grids
    write_xml_variable(xml_file, 'grid_label'           , grid_label             )
    write_xml_variable(xml_file, 'frequency'            , frequency              )
    write_xml_variable(xml_file, 'region'               , region                 )
    write_xml_variable(xml_file, 'realm'                , realm                  )

    # Example:
    #  MIP-DRS7
    #  CMIP7
    #  CMIP
    #  EC-Earth-Consortium
    #  EC-Earth3-ESM-1-1
    #  esm-piControl
    #  r1i1p1f1
    #  glb
    #  mon
    #  tas
    #  tavg-h2m-hxy-u
    #  g114
    #  v20261216
    cmip7_drs = '{}/{}/{}/{}/{}/{}/{}/{}/{}/{}/{}/{}/{}/'.format( \
     drs_specs      ,
     mip_era        ,
     activity_id    ,
     institution_id ,
     source_id      ,
     experiment_id  ,
     variant_label  ,
     region         ,
     frequency      ,
     variable_id    ,
     branding_suffix,
     grid_label     ,
     version_date
    )
    write_xml_variable(xml_file, 'cmip7_drs'            , cmip7_drs              )
    # MIP-DRS7/CMIP7/CMIP/EC-Earth-Consortium/EC-Earth4-ESM/esm-piControl/r1i1p1f1/glb/fx/VARPLACEHOLDER/B_SPLACEHOLDER/g114/v20270101/

    # Example:
    #  tas_tavg-h2m-hxy-u_mon_glb_g114_EC-Earth3-ESM-1-1_esm-piControl_r1i1p1f1_185001-185512.nc
    cmip7_file_name = '{}_{}_{}_{}_{}_{}_{}{}.nc'.format( \
     cmip7_compound_name,
     frequency          ,
     region             ,
     grid_label         ,
     source_id          ,
     experiment_id      ,
     variant_label      ,
     timestamp
    )
    write_xml_variable(xml_file, 'cmip7_file_name'      , cmip7_file_name        )

    xml_file.write('      </variable_group>\n')

    xml_file.write('      <variable_group type="double">\n')
    write_xml_variable(xml_file, 'branch_time_in_child' ,    30.0) # Needs to be provide from yml or autodetect
    write_xml_variable(xml_file, 'branch_time_in_parent', 10800.0) # Needs to be provide from yml or autodetect
    xml_file.write('      </variable_group>\n')

    # Eample for integer attribute values for XIOS3:
   #xml_file.write('      <variable_group type="integer">\n')
   #write_xml_variable(xml_file, 'realization_index'   , 1)
   #write_xml_variable(xml_file, 'initialization_index', 1)
   #write_xml_variable(xml_file, 'physics_index'       , 1)
   #write_xml_variable(xml_file, 'forcing_index'       , 1)
   #xml_file.write('      </variable_group>\n')

    # To figure out (those were written in the CMIP7 ECE3 cmorised data:
   #write_xml_variable(xml_file, '_AXIS_ENTRY_FILE'           , '../../resources/cmip7-cmor-tables/tables/CMIP7_coordinate.json'     )
   #write_xml_variable(xml_file, '_FORMULA_VAR_FILE'          , '../../resources/cmip7-cmor-tables/tables/CMIP7_formula_terms.json'  )
   #write_xml_variable(xml_file, '_cmip7_option'              , 1                                                                    )
   #write_xml_variable(xml_file, '_controlled_vocabulary_file', '../../resources/cmip7-cmor-tables/tables-cvs/cmor-cvs.json'         )
   #write_xml_variable(xml_file, 'outpath'                    , '/home/reerink/cmorised-results/converted-to-cmip7/CE42-test/'       )
    return


def write_xml_file_group_opening(xml_file, file_group_id):
    xml_file.write('  <file_group id="{}">\n'.format(file_group_id))
    return


def write_xml_file_group_closing(xml_file):
    xml_file.write('  </file_group>\n')
    return


def write_xml_file_closing(xml_file):
    xml_file.write('</file_definition>\n')
    xml_file.close()
    return


def write_xml_file_group(file_def_file, id_file_group, model_dict, verbose):
    # ii corresponds with: grid
    # jj corresponds with: frequency
    # mm corresponds with: realm
    # kk corresponds with: region
    write_xml_file_group_opening(file_def_file, id_file_group)
    for ii in model_dict:
     for jj in model_dict[ii]:
      for mm in model_dict[ii][jj]:
       if mm == 'ocnBgchem':
        # Deselecting the PISCES variables currently.
        pass
       else:
        for kk in model_dict[ii][jj][mm]:
         if model_dict[ii][jj][mm][kk] != []:
          # Write the non empty lists:
          if verbose: print(' {:18} {:8} {:9} {:9} {}'.format(ii, jj, mm, kk, len(model_dict[ii][jj][mm][kk])))
          write_file_group_body_to_xml_file(file_def_file, ii, jj, mm, kk, model_dict[ii][jj][mm][kk])
    write_xml_file_group_closing(file_def_file)
    return


def map_to_xios_freq(frequency):
    # Those frequency strings which differ in XIOS from CMIP7 are mapped:
    if   frequency == 'fx':
         frequency =  '1y'   # in combination with operation='once'
    elif frequency == 'subhrPt':
         frequency =  '15mi'
    elif frequency == '1hr':
         frequency =  '1h'
    elif frequency == '3hr':
         frequency =  '3h'
    elif frequency == '6hr':
         frequency =  '6h'
    elif frequency == '1hrPt':
         frequency =  '1h'
    elif frequency == '3hrPt':
         frequency =  '3h'
    elif frequency == '6hrPt':
         frequency =  '6h'
    elif frequency == '1hrCM':
         frequency =  '1h'
    elif frequency == 'day':
         frequency =  '1d'
    elif frequency == 'mon':
         frequency =  '1mo'
    elif frequency == 'yr':
         frequency =  '1y'
    elif frequency == 'dec':
         frequency =  '10y'
    return frequency


def write_file_group_body_to_xml_file(xml_file, grid, output_freq, realm, region, list_with_xml_lines_of_group):
    # Add a group only if it has some content:
    if len(list_with_xml_lines_of_group) != 0:
    #if region == 's30': region = '30S-90S'
     if region == 's30': region = '30Sto90S'
     group_id  = realm.strip() + '_' + grid.strip() + '_' + output_freq.strip() + '_' + region.strip()
     xios_freq = map_to_xios_freq(output_freq.strip())
     if output_freq in ['fx']:
      split_freq = ''
     elif output_freq in ['yr', 'dec']:
      split_freq = ' split_freq="1y" split_freq_format="%y"'
     elif output_freq in ['mon']:
      split_freq = ' split_freq="1y" split_freq_format="%y%mo"'
     elif output_freq in ['day']:
      split_freq = ' split_freq="1y" split_freq_format="%y%mo%d"'
     elif output_freq in ['1hr', '3hr', '6hr']:
      split_freq = ' split_freq="1y" split_freq_format="%y%mo%d%h%mi"'

     if False:
      # The several line (classic) case:
      xml_file.write('    <file id="id_file_{}" name_suffix="_{}" output_freq="{}"{}\n'.format(group_id, group_id, xios_freq, split_freq))
      xml_file.write('      {%- if model_config.xios.xios3_finetuning %}\n')
      xml_file.write('        mode="write" gatherer="ugatherer" writer="uwriter" using_server2="true"\n')
      xml_file.write('      {%- endif %}\n')
      xml_file.write('    >\n')
     else:
      # One line case:
      xios3_finetuning_if_block = ' {%- if model_config.xios.xios3_finetuning %} mode="write" gatherer="ugatherer" writer="uwriter" using_server2="true" {%- endif %}'
      xml_file.write('    <file id="id_file_{}" name_suffix="_{}" output_freq="{}"{} {}>\n'.format(group_id,
                                                                                                   group_id,
                                                                                                   xios_freq,
                                                                                                   split_freq,
                                                                                                   xios3_finetuning_if_block
                                                                                                  ))

     # Write the CMOR and ECE4 & genecec version attributes (the non-XIOS3 attributes):
     write_non_xios_attributes(xml_file, output_freq, region, grid, realm)

     if False:
      xml_file.write('      <variable_group type="string">\n')
      xml_file.write('       <variable name="{:10}> {:10} </variable>\n'.format('realm'    + '"', realm                    ))
      xml_file.write('       <variable name="{:10}> {:10} </variable>\n'.format('region'   + '"', region.replace('to', '-')))
      xml_file.write('      </variable_group>\n')
     for xml_line in list_with_xml_lines_of_group:
      xml_file.write('{}\n'.format(xml_line))
     xml_file.write('    </file>\n')
    return


def determine_operation_value(element):
  if   element.get('branding_suffix')[:5] == 'tavg-':
   operation = 'average'
  elif element.get('branding_suffix')[:4] == 'tpt-':
   operation = 'instant'
  elif element.get('branding_suffix')[:5] == 'tmax-':
   operation = 'maximum'
  elif element.get('branding_suffix')[:5] == 'tmin-':
   operation = 'minimum'
  elif element.get('branding_suffix')[:3] == 'ti-':
   operation = 'once'
 #elif element.get('branding_suffix')[:3] == 'tmaxavg-':
 # operation = ''                                            # Achieve: Daily Maximum
 #elif element.get('branding_suffix')[:3] == 'tminavg-':
 # operation = ''                                            # Achieve: Daily Minimum
 #elif element.get('branding_suffix')[:3] == 'tclm-':
 # operation = ''                                            # Achieve: temporal_shape="climatology", i.e. a 30 year mean of monly means [Standard climatology (time2 dimensions)]
 #elif element.get('branding_suffix')[:3] == 'tclmdc-':
 # operation = ''                                            # Achieve: temporal_shape="diurnal-cycle", i.e. a 30 year mean of hourly means [diurnal mean climatology (a daily cycle pattern averaged over a reference climatological period), using the time3 dimension]
  else:
   operation = 'unknown'
  return operation


templates_xios_path = '~/ec-earth/ecearth4/scripts/runtime/templates/xios/'
grid_def_paths  = [templates_xios_path + 'grid_def_nemo.xml.j2']
field_def_paths = [templates_xios_path + 'field_def_nemo-oce.xml.j2'      , \
                   templates_xios_path + 'field_def_nemo-ice.xml.j2'      , \
                   templates_xios_path + 'field_def_nemo-pisces.xml.j2'   , \
                   templates_xios_path + 'field_def_nemo-innerttrc.xml.j2', \
                   templates_xios_path + 'field_def_oifs_raw.xml.j2'      , \
                   templates_xios_path + 'field_def_oifs_noncmip6.xml.j2' , \
                   templates_xios_path + 'field_def_oifs_cmip6.xml.j2'    , \
                   templates_xios_path + 'context_nemo.xml.j2'              \
                  ]


def load_valid_xios_ids_0(field_def_paths):
  valid_ids = set()
  for path in field_def_paths:
    root = ET.parse(os.path.expanduser(path)).getroot()
    for tag in ("field", "variable"):
      for elem in root.iter(tag):
        if "id" in elem.attrib:
          valid_ids.add(elem.attrib["id"])
  return valid_ids


def load_valid_xios_ids(xml_paths, tags=("field", "variable")):
  valid_ids = set()
  for path in xml_paths:
    root = ET.parse(os.path.expanduser(path)).getroot()
    for tag in tags:
      for elem in root.iter(tag):
        if "id" in elem.attrib:
          valid_ids.add(elem.attrib["id"].strip())
  return valid_ids


def is_field_supported(fref, grid_ref, expression, valid_id_list, valid_grid_list):
  # 1a. Check wheter the field_ref exists in the list of valid ids of the field_def files
  if fref and fref not in valid_id_list:
   print(' Omit-case-A {:18} because the field_def files do not contain this referenced ID.'.format(str(fref)))
   return False
  # 1b. Check wheter the grid_ref exists in the list of valid ids of the grid_def files
  if grid_ref and grid_ref not in valid_grid_list:
   print(' Omit-case-C {:18} because the grid_def files do not contain this grid ID: {}'.format(str(fref), grid_ref))
   return False
  # 1c. Exclude the variable basins with grid_ref="grid_basin"
  if fref == 'basins':
   print(' Omit-case-D {:18} because the grid_basin ID does not exist: {}'.format(str(fref), grid_ref))
   return False
  # 2. Check whether the variables inside an inline expressions (e.g. "100 - this" or "varA / varB")
  # exist in the field_def files
  if expression != 'None':
   if expression.strip() != '':
    tokens = set(re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b", expression))
    # Exclude XIOS keywords/math functions
    reserved = {
        "this",
        "sqrt",
        "exp",
        "log",
        "log10",
        "abs",
        "sin",
        "cos",
        "tan",
        "min",
        "max",
    }
    if not (tokens - reserved).issubset(valid_id_list):
     print(' Omit-case-B {:18} because the field_def files do not contain a referenced ID in its expression: {}.'.format(str(fref), expression.strip()))
     return False
  return True


def generate_xml_line_for_variable(cmip7_element, field_id, verbosity):
    if cmip7_element.get('expression'):
     if cmip7_element.get('expression') != 'None':
      expression = cmip7_element.get('expression').replace('&','&amp;').replace('<','&lt;')
     else:
      expression = ''
    else:
     expression = ''

    # Taking the grid_ref, freq_op, freq_offset and operation from the ECE4 inherited field_def file if available:
    grid_ref    = ''
    operation   = ''
    freq_op     = ''
    freq_offset = ''
    # Set first the xpath search for iterating through the field_def file:
    xpath_expression_fd = './/field[@id="' + field_id + '"]'
    match_fd = 0
    for element_fd in root_ece_field_def.findall(xpath_expression_fd):
     if element_fd.get('grid_ref'   ): grid_ref    = element_fd.get('grid_ref')
     if element_fd.get('freq_op'    ): freq_op     = element_fd.get('freq_op')
     if element_fd.get('freq_offset'): freq_offset = element_fd.get('freq_offset')
     if element_fd.get('operation'  ): operation   = element_fd.get('operation')
     match_fd += 1
     if verbosity >= 2: print(' A  fd match for {:25} with i = {}'.format(field_id, match_fd))
    if match_fd == 0:
     if verbosity >= 1: print(' No fd match for {:25} with i = {}'.format(field_id, match_fd))
     # Initialisation required because this variable is a returned function argument.
     element_fd = None

    operation_based_on_branding = determine_operation_value(cmip7_element)

    if operation != operation_based_on_branding:
     # Filtering out the inherited cases which have an empty string:
     if operation != '':
      message = ' Warning: The inherited operation differs from the branding one: {:8} -vs- {:8} for {:23} for {}'.format( \
                   operation, \
                   operation_based_on_branding, \
                   field_id, \
                   cmip7_element.get('cmip7_compound_name'))
      message_list_of_operation_comparsion.append(message)
     # Give preference to the operation value from the CMIP7 branding:
     operation = operation_based_on_branding
    # Set a special case (overrule):
    if field_id in ['uocetr_vsum_cumul']:
     operation = 'instant'

    branding_suffix = cmip7_element.get('branding_suffix')
    region          = cmip7_element.get('region')
   #if '-hm-' in branding_suffix or dimensions.strip() == "time":
    if '-hm-' in branding_suffix:
     #print('Catch horizontal mean: {}'.format(cmip7_element.get('cmip7_compound_name')))
      if field_id == "sss":
        if region == "30S-90S":
          field_id = "sss_30S_90S"
          grid_ref = "grid_T_hm_30S_90S"
        else:
          grid_ref = "grid_T_hm"


    if True:
     # Omit all non set attributes:
     attribute_grid        = 'grid_ref="'    + grid_ref    + '"'
     attribute_operation   = 'operation="'   + operation   + '"'
     attribute_freq_op     = 'freq_op="'     + freq_op     + '"'
     attribute_freq_offset = 'freq_offset="' + freq_offset + '"'
    #if grid_ref    == '': attribute_grid        = ''
     if operation   == '': attribute_operation   = ''
     if freq_op     == '': attribute_freq_op     = ''
     if freq_offset == '': attribute_freq_offset = ''

    xml_line = ('      <field  enabled="True" '\
                             ' field_ref={:25}' \
                             ' {:29}' \
                             ' unit={:20}' \
                             ' {:20}' \
                             ' {:28}' \
                             ' {:32}' \
                             ' name={:55}' \
                             ' long_name={:132}' \
                             ' standard_name={:160}' \
#               ' > {:81}</field>'.format( \
                ' > {:81}</field>  <!-- ' \
                             ' priority={:10}' \
                            #' modeling_realm={:33}' \
                            #' region={:12}' \
                            #' frequency={:12}' \
                             ' dimensions={:45}' \
                             ' branding_suffix={:25}' \
                             ' cmip6_table={:14}' \
                             ' physical_parameter_name={:28}' \
                             ' ifs_shortname={:13}' \
                             ' varname_code={:25}' \
                ' -->'.format( \
                '"' +                    field_id                  + '"', \
                attribute_grid                                          , \
                '"' + cmip7_element.get('units'                  ) + '"', \
                attribute_operation                                     , \
                attribute_freq_op                                       , \
                attribute_freq_offset                                   , \
                '"' + cmip7_element.get('cmip7_compound_name'    ) + '"', \
                '"' + cmip7_element.get('long_name'              ) + '"', \
                '"' + cmip7_element.get('standard_name'          ) + '"', \
                ' ' +                    expression                + ' ', \
                '"' + cmip7_element.get('priority'               ) + '"', \
               #'"' + cmip7_element.get('modeling_realm'         ) + '"', \
               #'"' + cmip7_element.get('region'                 ) + '"', \
               #'"' + cmip7_element.get('frequency'              ) + '"', \
                '"' + cmip7_element.get('dimensions'             ) + '"', \
                '"' + cmip7_element.get('branding_suffix'        ) + '"', \
                '"' + cmip7_element.get('cmip6_table'            ) + '"', \
                '"' + cmip7_element.get('physical_parameter_name') + '"', \
                '"' + cmip7_element.get('ifs_shortname'          ) + '"', \
                '"' + cmip7_element.get('varname_code'           ) + '"') \
               )
    return element_fd, xml_line


def add_xml_line_to_selected_group(cmip7_element, field_id, list_cluster, message_list):
   if field_id in ['uocetr_vsum_cumul']:
    print(' Warning: Due to implemtation issues {:20} is not included in the output'.format(field_id))
   elif field_id in ['botpres'] and cmip7_element.get('physical_parameter_name') == 'pso':
     print(' Warning: Due to implemtation issues {:20} is not included in the output'.format(field_id))
  #elif field_id in ['sophtvtr', 'sophteiv', 'sophtove', 'sophtove', 'sopstvtr', 'sopstove', 'sopstove', 'zomsf']:
  # print(' Omit the diaptr ptr variable {}'.format(field_id))
  #elif field_id in ['sshthster']:
  # print(' Omit {} which is based on the sali_ref_clim_monthly.nc (woa13-levitus-L75.nc) file'.format(field_id))
   else:
    model_component = cmip7_element.get('model_component')
    output_freq     = cmip7_element.get('frequency')
    realm           = cmip7_element.get('modeling_realm').split(' ', 1)[0] # In case multiple realms, take the first one
    region          = cmip7_element.get('region')
    if region == '30S-90S': region = 's30'
    # Generate the XML file line for one variable, also make the inherited field_def info of
    # this variable available at this level in this function:
    element_fd, xml_line = generate_xml_line_for_variable(cmip7_element, field_id, verbosity_level)
    # Note that this method does not create a new XML tree, but with the group knowledge the
    # XML file is directly written
    if   model_component == 'nemo':

     if element_fd == None:
          # The dimension deltasigt is a new scalar coordinate introduced in the CMIP7 Data Request. It stands for the density threshold criterion (Delta sigma_t) used to compute specific mixed layer properties\u2014most notably for variables like mlotstsq (Ocean Mixed Layer Thickness Square Defined by Delta Sigma-T of 0.03 kg m-3)
          # The dimension osurf (ocean surface) is a new coordinate introduced in the CMIP7 DR. It explicitly replaces legacy depth coordinate tags (like depth0m or d0m) for ocean variables sampled at the sea surface layer.
          # The iceband is related to the ncatice coordinate in NEMO.
          # The olayer coordinate (ocean layer) is another structural addition used in CMIP7 data requests. It tracks quantities that are integrated or evaluated over specific defined physical layers of the ocean column (such as the upper 100 m, the upper 200m, or mixed layer subsets) rather than continuous, full-depth 3D profiles.
          if   cmip7_element.get('dimensions') == 'longitude latitude time'           or \
               cmip7_element.get('dimensions') == 'longitude latitude time deltasigt' or \
               cmip7_element.get('dimensions') == 'longitude latitude time osurf'     or \
               cmip7_element.get('dimensions') == 'longitude latitude iceband time'   or \
               'longitude latitude time olayer' in cmip7_element.get('dimensions')       :
                if   field_id[0] == 'u':
                      grid = 'U_2D'
                      print(' Inform: in olevel determination the grid_ref="U_2D" is set for {}'.format(field_id))
                elif field_id[0] == 'v':
                      grid = 'V_2D'
                      print(' Inform: in olevel determination the grid_ref="V_2D" is set for {}'.format(field_id))
                else:
                      grid = 'T_2D'
                     #print(' Inform: in olevel determination the grid_ref="T_2D" is set for {}'.format(field_id))
          elif cmip7_element.get('dimensions') == 'longitude latitude olevel time':
                if   field_id[0] == 'u':
                      grid = 'U_3D'
                      print(' Inform: in olevel determination the grid_ref="U_3D" is set for {}'.format(field_id))
                elif field_id[0] == 'v':
                      grid = 'V_3D'
                      print(' Inform: in olevel determination the grid_ref="V_3D" is set for {}'.format(field_id))
                elif field_id[0] == 'w':
                      grid = 'W_3D'
                      print(' Inform: in olevel determination the grid_ref="W_3D" is set for {}'.format(field_id))
                else:
                      grid = 'T_3D'
                     #print(' Inform: in olevel determination the grid_ref="T_3D" is set for {}'.format(field_id))
          elif cmip7_element.get('dimensions') == 'time':
                 grid = 'time'
          else:
                grid = 'other'
                message_list['grid'].append(' Warning: case {:3} not covered in {:4} part with element_fd = None with {:48} {:6} {:12} {}'.format( \
                         output_freq                                           , \
                         model_component.upper()                               , \
                         'dimensions="' + cmip7_element.get('dimensions') + '"', \
                         cmip7_element.get('priority')                         , \
                         cmip7_element.get('status')                           , \
                         cmip7_element.get('cmip7_compound_name')))

          # Intervention in order to set the empty grid_ref's. Maybe there is a better way to implement this.
          xml_line = xml_line.replace('grid_ref=""         ', 'grid_ref="grid_{}"'.format(grid))

     else:
      if element_fd.get('grid_ref'):
       grid = element_fd.get('grid_ref').replace('grid_', '')
      else:
       grid = 'other'

    elif model_component == 'ifs' or \
         model_component == 'tm5'    :
    #if element_fd == None:
          if   cmip7_element.get('dimensions') == 'longitude latitude time'             or \
               cmip7_element.get('dimensions') == 'longitude latitude time1'               :
                grid = 'reduced_sfc'
          elif cmip7_element.get('dimensions') == 'longitude latitude time height2m'    or \
               cmip7_element.get('dimensions') == 'longitude latitude time1 height2m'   or \
               cmip7_element.get('dimensions') == 'longitude latitude time4 height2m'      :
                grid = 'reduced_sfc'
          elif cmip7_element.get('dimensions') == 'longitude latitude time height10m'   or \
               cmip7_element.get('dimensions') == 'longitude latitude time1 height10m'  or \
               cmip7_element.get('dimensions') == 'longitude latitude time4 height10m'     :
                grid = 'reduced_sfc'
          elif cmip7_element.get('dimensions') == 'longitude latitude time height100m'  or \
               cmip7_element.get('dimensions') == 'longitude latitude time1 height100m'    :
                grid = 'reduced_sfc'
          elif cmip7_element.get('dimensions') == 'longitude latitude time sdepth10cm'  or \
               cmip7_element.get('dimensions') == 'longitude latitude time1 sdepth10cm'    :
                grid = 'reduced_sfc'
          elif 'longitude latitude time p'  in cmip7_element.get('dimensions') or \
               'longitude latitude time1 p' in cmip7_element.get('dimensions')    :
                grid = 'reduced_sfc'
          elif cmip7_element.get('dimensions') == 'longitude latitude':
                grid = 'reduced_sfc'
          elif cmip7_element.get('dimensions') == 'longitude latitude alevel time'      or \
               cmip7_element.get('dimensions') == 'longitude latitude alevel time1'     or \
               cmip7_element.get('dimensions') == 'longitude latitude alevel time2'        :
                grid = 'reduced_ml'
          elif cmip7_element.get('dimensions') == 'longitude latitude plev3 time1':
                grid = 'reduced_plev3'
          elif cmip7_element.get('dimensions') == 'longitude latitude plev7h time1':
                grid = 'reduced_plev7h'
          elif cmip7_element.get('dimensions') == 'longitude latitude plev19 time':
                grid = 'reduced_plev19'
          elif cmip7_element.get('dimensions') == 'latitude plev39 time':
                grid = 'lat_plev39'
          elif cmip7_element.get('dimensions') == 'time':
                grid = 'time'
          elif cmip7_element.get('dimensions') == 'longitude latitude sdepth time':
                grid = 'reduced_sfc_sdepth'
          elif cmip7_element.get('dimensions') == 'longitude latitude sdepth':
                grid = 'reduced_sfc_sdepth'
          else:
                grid = 'other'
                message_list['grid'].append(' Warning: case {:3} not covered in {:4} part with element_fd = None with {:48} {:6} {:12} {}'.format( \
                         output_freq                                           , \
                         model_component.upper()                               , \
                         'dimensions="' + cmip7_element.get('dimensions') + '"', \
                         cmip7_element.get('priority')                         , \
                         cmip7_element.get('status')                           , \
                         cmip7_element.get('cmip7_compound_name')))
    #else:
    # if element_fd.get('grid_ref'):
    #  grid = element_fd.get('grid_ref').replace('grid_', '')
    # else:
    #  grid = 'other'
    else:
     print(' Warning: Component {} not implemented yet here.'.format(model_component))

    # Special case for horizontal mean (hm) variables in the variable group below, end up as scalar:
    if field_id in ["sss", "sss_30S_90S"]:
     if "-hm-" in cmip7_element.get('branding_suffix'):
      grid = 'scalar'

    if output_freq in ['fx', '1hr', '3hr', '6hr', 'day', 'mon', 'yr', 'dec']:
     if realm in ['ocean', 'seaIce', 'ocnBgchem', 'atmos', 'aerosol', 'atmosChem', 'landIce', 'land']:
      if region in ['glb', 'nh', 'sh', 's30', 'grl']:
       list_cluster[grid][output_freq][realm][region].append(xml_line)
      else:
       message_list['region'].append(' Warning: unknown region: {:20} {:9} {:7} {}'.format(grid, output_freq, realm, region))
     else:
      message_list['realm'].append(' Warning: unknown realm: {:20} {:7} {:9} {}'.format(grid, output_freq, realm, region))
    else:
     message_list['freq'].append(' Warning: unknown output_freq: {:20} {:7} {:9} {}'.format(grid, output_freq, realm, region))
    return


def map_to_lpjg_freq(frequency):
    # Determine the LPJG frequency naming in the .ins file
    if   frequency == 'day':
         lpjg_freq =  'daily'
    elif frequency == 'mon':
         lpjg_freq =  'monthly'
    elif frequency == 'yr':
         lpjg_freq =  'yearly'
    else:
         print(' Unknown LPJG frequency: {}'.format(element_dr.get('frequency')))
         sys.exit(' Stop in: {} due to unknown LPJG frequency'.format(sys.argv[0]))
    return lpjg_freq


def add_lpjg_ins_line(element_dr, list_of_lpjg_ins_lines, message_list_lpjg_ins_vars):
    # Determine the CMIP6 LPJG CMOR name for in the .ins file:
    lpjg_var  = element_dr.get('physical_parameter_name')
    lpjg_freq = map_to_lpjg_freq(element_dr.get('frequency'))
    # Compose the LPJG .ins line for the considered CMIP7 variable - frequency combination:
    lpjg_ins_file_line = 'file_{}_{} "{}_{}.out"'.format(lpjg_var, lpjg_freq, lpjg_var, lpjg_freq)
    # Append the .ins file line for this CMIP7 variable - frequency combination to the list of .ins lines:
    list_of_lpjg_ins_lines.append(lpjg_ins_file_line)
    # Besides, create a message list for this includive printing the cmip7_compound_name:
    message = ' {:66} {}'.format(lpjg_ins_file_line, element_dr.get('cmip7_compound_name'))
    message_list_lpjg_ins_vars.append(message)
    return


def write_lpjg_ins_file(lpjg_ins_file_filename, list_of_lpjg_ins_lines):
    Path(lpjg_ins_file_filename).parent.mkdir(parents=True, exist_ok=True) # Ensure the dir and subdirs are created
    lpjg_ins_file_file = open(lpjg_ins_file_filename, 'w')
    for lpjg_ins_line in list_of_lpjg_ins_lines:
     lpjg_ins_file_file.write('{}\n'.format(lpjg_ins_line))
    return


if len(sys.argv) == 2:

  if __name__ == "__main__": config = {}                       # python config syntax

  config_filename = sys.argv[1]                                # Reading the config file name from the argument line
  if os.path.isfile(config_filename) == False:                 # Checking if the config file exists
   print(error_message, ' The config file ', config_filename, '  does not exist.\n')
   sys.exit()
  exec(open(config_filename).read(), config)                   # Reading the config file

  # Echo the exact call of the script in the log messages:
  print(' Running:\n  {:} {:}\n'.format(sys.argv[0], sys.argv[1]))

  # The input files:
  dr_filename                 = os.path.expanduser(config['data_request_filename'      ]) # data_request_filename       = 'xml-files/experiment-requests/cmip7-request-v1.2.2.6-esm-hist-priority-ordered.xml'
  identified_filename         = os.path.expanduser(config['identified_filename'        ]) # identified_filename         = 'xml-files/genecec-cmip7/identify-ece4-cmip7/cmip7-request-v1.2.2.6-all-full-identified-freq-mc-prio.xml'
  ece_field_def_filename      = os.path.expanduser(config['ece_field_def_filename'     ]) # ece_field_def_filename      = 'xml-files/genecec-cmip7/ec-earth-definition/ec-earth-definition-inherited-neat-formatted.xml'

  # The outnput files:
  ece4_file_def_filename_nemo = os.path.expanduser(config['ece4_file_def_filename_nemo']) # ece4_file_def_filename_nemo = 'xml-files/genecec-cmip7/ec-earth-file_def-files/ec-earth-4-file_def-nemo.xml'
  ece4_file_def_filename_oifs = os.path.expanduser(config['ece4_file_def_filename_oifs']) # ece4_file_def_filename_oifs = 'xml-files/genecec-cmip7/ec-earth-file_def-files/ec-earth-4-file_def-oifs.xml'
  ece4_file_def_filename_m7   = os.path.expanduser(config['ece4_file_def_filename_m7'  ]) # ece4_file_def_filename_m7   = 'xml-files/genecec-cmip7/ec-earth-file_def-files/ec-earth-4-file_def-m7.xml'
  ece4_file_def_filename_all  = os.path.expanduser(config['ece4_file_def_filename_all' ]) # ece4_file_def_filename_all  = 'xml-files/genecec-cmip7/ec-earth-file_def-files/ec-earth-4-file_def.xml'
  ece4_lpjg_ins_filename      = os.path.expanduser(config['ece4_lpjg_ins_filename'     ]) # ece4_lpjg_ins_filename      = 'xml-files/genecec-cmip7/ec-earth-file_def-files/lpjg-cmip7-output.ins'

  # Options:
  verbosity_level             =                    config['verbosity_level'            ]  # verbosity_level             = 0          # Default 0     options: 0-3
  show_warnings               =                    config['show_warnings'              ]  # show_warnings               = True       # Default True  options: True, False


  # Loading the XML input files:
  root_dr            = root_of_xml_file(dr_filename           , 'data request'            , verbosity_level > 0)
  root_identified    = root_of_xml_file(identified_filename   , 'identified'              , verbosity_level > 0)
  root_ece_field_def = root_of_xml_file(ece_field_def_filename, 'ECE4 inherited field_def', verbosity_level > 0)

  valid_ids = load_valid_xios_ids(field_def_paths)
 #valid_id_list = load_valid_xios_ids(field_def_paths)
  valid_grid_list = load_valid_xios_ids(grid_def_paths, tags=("grid",))
 #print_message_list(field_def_paths)
 #print_message_list(valid_ids)

  list_of_lpjg_ins_lines               = []
  message_list_of_operation_comparsion = []
  message_list_lpjg_ins_vars           = []
  warnings_nemo = {'grid': [], 'freq': [], 'realm' : [], 'region' : []} # dict with four message lists
  warnings_oifs = {'grid': [], 'freq': [], 'realm' : [], 'region' : []} # dict with four message lists
  warnings_m7   = {'grid': [], 'freq': [], 'realm' : [], 'region' : []} # dict with four message lists

  # Iterate over the variables in the (experiment) CMIP7 data request (including unidentified variables):
  for element_dr in root_dr.findall('.//variable'):
   # Set the xpath search for iterating through the identified file:
   selected_attribute_dr       = 'cmip7_compound_name'
   selected_attribute_dr_value = element_dr.get(selected_attribute_dr)
   xpath_expression_identified = './/variable' + '[@' + selected_attribute_dr + '="' + selected_attribute_dr_value + '"]'
   match_identified = 0
   for element_identified in root_identified.findall(xpath_expression_identified):
    match_identified += 1

    model_component = element_identified.get('model_component')
    if model_component == 'nemo':
     # Check whether the used field_ref has a corresponding existing id in one of the field_def files,
     # if not omit this variable and print a log message
     if(is_field_supported(element_identified.get('varname_code'), \
                           element_identified.get('grid_ref')    , \
                           element_identified.get('expression')  , \
                           valid_ids, valid_grid_list)):
      # The varname_code is based on the ECE ping file for NEMO via the request or identified files
      add_xml_line_to_selected_group(element_identified                     , \
                                     element_identified.get('varname_code') , \
                                     nemo_dict                              , \
                                     warnings_nemo                            \
                                    )
    elif model_component == 'ifs':
     # Handling the OIFS cases in order to create the OIFS file_def file
     add_xml_line_to_selected_group(element_identified                     , \
                                    element_identified.get('ifs_shortname'), \
                                    oifs_dict                              , \
                                    warnings_oifs                            \
                                   )
    elif model_component == 'tm5':
     # Handling the M7 cases in order to create the M7 file_def file
     add_xml_line_to_selected_group(element_identified                     , \
                                    element_identified.get('varname_code') , \
                                    m7_dict                                , \
                                    warnings_m7                              \
                                   )
    elif model_component == 'lpjg':
     # Handling the LPJG cases in order to create the LPJG configuration .ins file
     add_lpjg_ins_line(element_dr, list_of_lpjg_ins_lines, message_list_lpjg_ins_vars)
    else:
     print(' Warning: the component {} is not covered.'.format(model_component))


  print()
  # Write the NEMO file_def XML file with all the id's:
  ecearth_nemo_file_def_file = write_xml_file_opening(ece4_file_def_filename_nemo, 'nemo')
  write_xml_file_group(ecearth_nemo_file_def_file, 'id_file_group_ocean'     , nemo_dict, verbosity_level > 0)
  write_xml_file_closing(ecearth_nemo_file_def_file)

  print()
  # Write the OIFS file_def XML file with all the id's:
  ecearth_oifs_file_def_file = write_xml_file_opening(ece4_file_def_filename_oifs, 'oifs')
  write_xml_file_group(ecearth_oifs_file_def_file, 'id_file_group_atmosphere', oifs_dict, verbosity_level > 0)
  write_xml_file_closing(ecearth_oifs_file_def_file)

  print()
  # Write the M7 file_def XML file with all the id's:
  ecearth_m7_file_def_file = write_xml_file_opening(ece4_file_def_filename_m7, 'oifs')
  write_xml_file_group(ecearth_m7_file_def_file,   'id_file_group_atmosphere', m7_dict  , verbosity_level > 0)
  write_xml_file_closing(ecearth_m7_file_def_file)

  # In case we would prefer to have one XML file_def file for ECE4 (NEMO + OIFS + M7):
  ecearth_file_def_file = write_xml_file_opening(ece4_file_def_filename_all, 'ece')
  write_xml_file_group(ecearth_file_def_file     , 'id_file_group_ocean'     , nemo_dict, False)
  write_xml_file_group(ecearth_file_def_file     , 'id_file_group_atmosphere', oifs_dict, False)
  write_xml_file_group(ecearth_file_def_file     , 'id_file_group_aerosol'   , m7_dict  , False)
  write_xml_file_closing(ecearth_file_def_file)

  # Writing the LPJG .ins congiguration file for the specified data request:
  write_lpjg_ins_file(ece4_lpjg_ins_filename, list_of_lpjg_ins_lines)

  # Deactivate because the jinja syntax (if-blocks) cause an error as long the jinja is not rendered to pure XML:
  if False:
   # Test the XML syntax by loading these XML file_def files:
   root_ece_file_def_nemo = root_of_xml_file(ece4_file_def_filename_nemo, 'file_def')
   root_ece_file_def_oifs = root_of_xml_file(ece4_file_def_filename_oifs, 'file_def')
   root_ece_file_def_m7   = root_of_xml_file(ece4_file_def_filename_m7  , 'file_def')
   root_ece_file_def_all  = root_of_xml_file(ece4_file_def_filename_all , 'file_def')

  # Print the warning messages for fields which are not in the fd file:
  if show_warnings:
   # Print the message list for those variable-cases where the operation from inheriting differs
   # from the one deduced from the CMIP7 branding:
   print()
   print_message_list(message_list_of_operation_comparsion)

   print_message_list(warnings_nemo['grid'  ])
   print_message_list(warnings_oifs['grid'  ])
   print_message_list(warnings_m7  ['grid'  ])
   print_message_list(warnings_nemo['freq'  ])
   print_message_list(warnings_oifs['freq'  ])
   print_message_list(warnings_m7  ['freq'  ])
   print_message_list(warnings_nemo['realm' ])
   print_message_list(warnings_oifs['realm' ])
   print_message_list(warnings_m7  ['realm' ])
   print_message_list(warnings_nemo['region'])
   print_message_list(warnings_oifs['region'])
   print_message_list(warnings_m7  ['region'])

  # Print each .ins file line with the CMIP7 compound name attached:
  if verbosity_level > 2:
   print_message_list(message_list_lpjg_ins_vars)

  print('\n The script {} has finished, the resulting files are:\n  {}\n  {}\n  {}\n  {}\n  {}' \
        .format(sys.argv[0]                , \
                ece4_file_def_filename_nemo, \
                ece4_file_def_filename_oifs, \
                ece4_file_def_filename_m7  , \
                ece4_file_def_filename_all , \
                ece4_lpjg_ins_filename       \
               )
       )

else:
   print()
   print(' This script needs one argument: a config file name. E.g.:')
   print('  ', sys.argv[0], 'config-genecec-cmip7-file_def')
   print()
