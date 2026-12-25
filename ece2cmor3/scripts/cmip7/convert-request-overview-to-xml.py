#!/usr/bin/env python
# Thomas Reerink

# This script takes a request-overview file, as genereted by genecec for ECE3, and converts its content into an XML file in which for each variable all metadata
# is stored in attributes. An input request overview file is taken which covers the most ECE3 variables: the test-all pextra CC file for instance. Some attribute
# names are adiionally labeled in order to make clear whether the attribute content is based on the cmip6 or cmip7 data request.

# Relevance: This lists all CMOR variables which have been identified during the CMIP6 - EC-Earth3 phase. It gives the grib codes for the ECE3 IFS variables. It
# shows when a variable can be obtained from more than one model component (which involves the preferences).

# The current standard input file for this script is:
#  request-overview-cmip6-pextra-all-ECE3-CC.txt
# which equals:
# ~/cmorize/control-output-files/output-control-files-v462/cmip6-pextra/test-all-ece-mip-variables/request-overview-all-including-EC-EARTH-CC-preferences.txt

# Run this script like:
#  ./convert-request-overview-to-xml.py request-overview-cmip6-pextra-all-ECE3-CC.txt

import argparse
import xml.etree.ElementTree as ET
import os                                                       # for checking file or directory existence with: os.path.isfile or os.path.isdir
import sys                                                      # for aborting: sys.exit
import numpy as np                                              # for the use of e.g. np.multiply
import logging
import re
import json

error_message   = '\n \033[91m' + 'Error:'   + '\033[0m'        # Red    error   message
warning_message = '\n \033[93m' + 'Warning:' + '\033[0m'        # Yellow warning message

# Logging configuration
#logformat = "%(asctime)s %(levelname)s:%(name)s: %(message)s"
logformat  =             "%(levelname)s:%(name)s: %(message)s"
logdateformat = "%Y-%m-%d %H:%M:%S"
logging.basicConfig(level=logging.DEBUG, format=logformat, datefmt=logdateformat)

# Logger construction
log = logging.getLogger(__name__)

ifspar_attributes = ['target', 'source', 'convert', 'masked', 'interpolate', 'missval', 'fillval', 'expr']


def print_next_step_message(step, comment):
    print('\n')
    print(' ##############################################################################################')
    print(' ###  Part {:<2}:  {:73}   ###'.format(step, comment))
    print(' ##############################################################################################\n')


def parse_args():
    '''
    Parse command-line arguments
    '''
    # Positional (mandatory) input arguments
    parser = argparse.ArgumentParser(description=' Reading an ECE3 request-overview file and convert its content to an xml file.')
    parser.add_argument('request_file', help='The input ascii request-overview file')
    return parser.parse_args()


def normalize_ecmwf_vars(expression: str) -> str:
  """Converts var<N> (1 to 3 digits) to var128<0-padded-3-digits>.

  Leaves 6-digit variables (e.g., var126046) untouched.
  """

  def _replace(match):
    digits = match.group(1)
    if len(digits) <= 3:
      return "var128{}".format(digits.zfill(3))
    return match.group(0)

  return re.sub(r"\bvar(\d{1,6})\b", _replace, expression)


##def build_grib_to_ifs_map(xml_file: str) -> dict:
def build_grib_to_ifs_map(root) -> dict:
  """Parses the XML file and returns a mapping of {'varXXXXXX': 'ifs_code_name'},

  excluding GRIB table 126 (var126XXX).
  """
##tree = ET.parse(xml_file)
##root = tree.getroot()
  mapping = {}

  # Iterate over all elements that have both attributes
  for elem in root.findall(".//*[@grib_code_name][@ifs_code_name]"):
    grib_code = elem.get("grib_code_name", "").strip()
    ifs_name = elem.get("ifs_code_name", "").strip()

    # Exclude table 126 (e.g., var126046) and ensure both attributes are non-empty
    if grib_code and ifs_name and not grib_code.startswith("var126"):
      mapping[grib_code] = ifs_name

  return mapping


def replace_grib_with_ifs(expression: str, grib_to_ifs: dict) -> str:
  """Replaces all var<6-digit> occurrences in an expression using the lookup dictionary.

  Leaves table 126 variables or unmapped codes untouched.
  """

  def _replace(match):
    var_code = match.group(0)
    # Skip table 126 explicitly, otherwise look up in dictionary (fallback to original)
    if var_code.startswith("var126"):
      return var_code
    return grib_to_ifs.get(var_code, var_code)

  return re.sub(r"\bvar\d{6}\b", _replace, expression)


def write_ifspar_xml_content(output_file, var, grib_to_ifs_map):
    if var.get('table_override'):
     print(' The table_override attribute has not been added to the xml file for: cmip6_variable="{}" table_override="{}"'.format(var.get('target'), var.get('table_override')))

    expression = normalize_ecmwf_vars(var['expr'])
    expression = replace_grib_with_ifs(expression, grib_to_ifs_map)
    expression = expression.replace('&','&amp;').replace('<','&lt;')

    output_file.write('  <variable  cmip6_variable={:16}' \
                                  ' grib_code={:10}'      \
                                  ' convert={:16}'        \
                                  ' masked={:10}'         \
                                  ' interpolate={:10}'    \
                                  ' missval={:9}'         \
                                  ' fillval={:9}'         \
                                  ' expr={:500}'          \
                      ' >   </variable>\n'.format(        \
                                                  '"' + var['target'     ] + '"', \
                                                  '"' + var['source'     ] + '"', \
                                                  '"' + var['convert'    ] + '"', \
                                                  '"' + var['masked'     ] + '"', \
                                                  '"' + var['interpolate'] + '"', \
                                                  '"' + var['missval'    ] + '"', \
                                                  '"' + var['fillval'    ] + '"', \
                                                  '"' + expression         + '"'  \
                                                 ))


def main():

   args = parse_args()

   # Echo the exact call of the script in the log messages:
   logging.info('Running:\n\n {:} {:}\n'.format(sys.argv[0], sys.argv[1]))

   output_dir_name                  = 'xml-files/genecec-cmip7/'
   ifspar_xml_filename              = output_dir_name + 'ifspar-info.xml'
   request_overview_filename        = args.request_file
   request_overview_xml_filename    = output_dir_name + request_overview_filename.replace('.txt', '.xml')
   request_overview_xml_filename_nf = output_dir_name + request_overview_filename.replace('.txt', '-neat-formatted.xml')
   cmip6_cmip7_mapping_filename     = output_dir_name + 'cmip7-variables-and-metadata-all.xml'
   grib_table_xml_filename          = output_dir_name + 'grib-table.xml'


   # Read the CMIP6 - CMIP7 mapping XML file (which is produced by running: ./cmip6-cmip7-variable-mapping.py v1.2.2.6 -r )
   if os.path.isfile(cmip6_cmip7_mapping_filename) == False:
    print('{} The file {} does not exist.\n        Try running first:\n         ./cmip6-cmip7-variable-mapping.py -r v1.2.2.6\n'.format(error_message, cmip6_cmip7_mapping_filename))
    sys.exit(' Aborting the script: {}\n'.format(sys.argv[0]))
   tree_cmip6_cmip7_mapping = ET.parse(cmip6_cmip7_mapping_filename)
   root_cmip6_cmip7_mapping = tree_cmip6_cmip7_mapping.getroot()


   # Load the XML file with the ece2cmor grib table content:
   if os.path.isfile(grib_table_xml_filename) == False:
    print('{} The file {} does not exist.\n        Try running first:\n         ./convert-grib-table-to-xml.py {}\n'.format(error_message, grib_table_xml_filename, grib_table_xml_filename))
    sys.exit(' Aborting the script: {}\n'.format(sys.argv[0]))
   tree_grib_table = ET.parse(grib_table_xml_filename)
   root_grib_table = tree_grib_table.getroot()

   grib_to_ifs_short_name_map = build_grib_to_ifs_map(root_grib_table)

   # Test with surface / skin temp:
   if False:
    grib_code  = "235"
    grib_table = "128"
    xpath = './/variable[@grib_code="' + grib_code + '"]'
    for element in root_grib_table.findall(xpath):
     if element.get('grib_table') == grib_table:
      print(' ifs_code_name: {} {}'.format(element.get('ifs_code_name'), element.get('grib_table')))
   #for element in root_grib_table.findall('.//variable[@grib_code="235" and @grib_table="128"]'):   # Unfortunately this  and  does not work with elementree, though it is valid xpath
   # print(' ifs_code_name: {} {}'.format(element.get('ifs_code_name'), element.get('grib_table')))


   # Load the ece2cmor ifspar.json file:
   ifspar_json_filename = os.path.expanduser('../../resources/ifspar.json')                          # Reading the ifspar.json file
   if os.path.isfile(ifspar_json_filename) == False:                                                 # Checking if the ifspar.json file exists
    print(error_message, ' The', ifspar_json_filename, ' does not exist.\n')
    sys.exit()

   with open(ifspar_json_filename) as ifspar_json_file:
    ifspar = json.load(ifspar_json_file)
   ifspar_json_file.close()

   # Write the ifspar-info.xml file:
   with open(ifspar_xml_filename, mode='w', encoding='utf-8') as output_file:
    output_file.write('<ifspar_cmip6_ifs_instructions>\n')
    for var in ifspar:
      for ifs_attribute in ifspar_attributes:
       if var.get(ifs_attribute) == None: var[ifs_attribute] = 'None'
      if var.get('target') != None:
       # Catching the regular relations between the cmor target variables and their ifs grib codes or their intermediate code (ece2cmor3 table 129) & expression
       if isinstance(var['target'], list):
        target_list = var['target']
        for target in target_list:
         var['target'] = target
         write_ifspar_xml_content(output_file, var, grib_to_ifs_short_name_map)
       else:
        # The case with single targets (a string not placed in a list):
        write_ifspar_xml_content(output_file, var, grib_to_ifs_short_name_map)
    output_file.write('</ifspar_cmip6_ifs_instructions>\n')

   # Test: Load the xml file:
   tree_ifspar = ET.parse(ifspar_xml_filename)
   root_ifspar = tree_ifspar.getroot()

   if os.path.isfile(request_overview_filename) == False:
    print('{} The file {} does not exist.\n        This file should be in the repository.\n'.format(error_message, request_overview_filename))
    sys.exit(' Aborting the script: {}\n'.format(sys.argv[0]))

   # Split in path pf[0] & file pf[1]:
   pf = os.path.split(request_overview_filename)
   print('\n Reading the file: {}\n'.format(pf[1]))

   # Create the basic main structure which will be populated with the elements of the various ping files later on:
   root_main     = ET.Element('ecearth_request_overview')
  #el_nemo       = ET.SubElement(root_main, 'ecearth_nemo')
  #el_oifs       = ET.SubElement(root_main, 'ecearth_oifs')
  #el_lpjg       = ET.SubElement(root_main, 'ecearth_lpjg')
  #el_tm5        = ET.SubElement(root_main, 'ecearth_tm5')
  #el_co2box     = ET.SubElement(root_main, 'ecearth_co2box')
  #el_var_nemo   = ET.SubElement(el_nemo  , 'variable')
  #el_var_oifs   = ET.SubElement(el_oifs  , 'variable')
  #el_var_lpjg   = ET.SubElement(el_lpjg  , 'variable')
  #el_var_tm5    = ET.SubElement(el_tm5   , 'variable')
  #el_var_co2box = ET.SubElement(el_co2box, 'variable')

   # The column indices match those written in the write_varlist_ascii in checkvars.py:
   #  ofile.write('{:11} {:20} {:45} {:121} {:20} {}{}'
   i0 =        0
   i1 = i0 +  12
   i2 = i1 +  21
   i3 = i2 +  45
   i4 = i3 + 121
   i5 = i4 +  20
   # One issue with the length of the long_name of fLitterFire: Carbon Mass Flux from Litter, CWD or any non-Living Pool into Atmosphere
   #  Therefore shortend the word Atmosphere to Atmos

   with open(request_overview_filename) as request_overview_file:
    next(request_overview_file)                                # Skip the first header line
    for line in request_overview_file:
     if line.strip() != '':
      # Reading the request-overview file data line by line (i.e. variable by variable):
      cmip6_table    = line[i0:i1].strip()
      cmip6_variable = line[i1:i2].strip()
      dimensions     = line[i2:i3].strip()
      long_name      = line[i3:i4].strip()
      unit           = line[i4:i5].strip()
      comment        = line[i5:  ].strip()

      if 'ifs  code name' in comment:
       model_component = 'ifs'
      elif 'tm5  code name' in comment:
       model_component = 'tm5'
      elif 'nemo code name' in comment:
       model_component = 'nemo'
      elif 'lpjg code name' in comment:
       model_component = 'lpjg'
      elif 'co2box code name' in comment:
       model_component = 'co2box'
      else:
       model_component = 'unknown'
       print('WARNING: Unknown model component.')

      # Abstract the grib code or the var name:
      varname_code = comment.split("code name = ", 1)[1].strip()
      varname_code = varname_code.split(" | ", 1)[0]
      varname_code = varname_code.split(", expression", 1)[0]

      if ' | ' in comment:
       if False: print('{:12} {:21} {:45} {:115} {:20} {}'.format(cmip6_table, cmip6_variable, dimensions, long_name, unit, comment))
       match = re.search(r' \| (.+?) ', comment)
       if match:
        other_component = match.group(1).strip()
      else:
       other_component = 'None'

      if 'expression' in comment:
       # Obtain the bare expression part:
       if ' | ' in comment:
        match = re.search(r'expression = (.+?) \| ', comment)
        if match:
         expression = match.group(1).strip()
       else:
        expression = comment.split("expression = ", 1)[1].strip()
      else:
       expression = 'None'

      el_var = ET.Element('variable')

      # Add the metadata to the XML data tree:
      el_var.set('cmip6_table'    , cmip6_table    )
      el_var.set('cmip6_variable' , cmip6_variable )
      el_var.set('dimensions'     , dimensions     )
      el_var.set('unit'           , unit           )
      el_var.set('varname_code'   , varname_code   )
      el_var.set('model_component', model_component)
      el_var.set('other_component', other_component)
      el_var.set('long_name'      , long_name      )
      el_var.set('expression'     , expression     )
      el_var.set('comment'        , comment        )

      ET.indent(root_main, space='  ')
      root_main.append(el_var)

   ET.indent(root_main, space='  ')


   # Create the tree object for the fresh created root for our main structure:
   tree_main = ET.ElementTree(root_main)

   # Writing the combined result to a new xml file:
   tree_main.write(request_overview_xml_filename)

   if False:
    # Alphabetically ordering of attributes and tags, explicit tag closing (i.e with tag name), removing non-functional spaces
    xml_canonic_file_name = request_overview_xml_filename.replace('.xml', '-canonic.xml')
    with open(xml_canonic_file_name, mode='w', encoding='utf-8') as out_file:
     ET.canonicalize(from_file=request_overview_xml_filename, with_comments=True, out=out_file)


   # Load the xml file:
   tree_main = ET.parse(request_overview_xml_filename)
   root_main = tree_main.getroot()

   if False:
    for element in root_main.findall('.//variable[@model_component="ifs"]'):
     if '129' not in element.get('varname_code'):
      print(' Test XML file: {} {}'.format(element.tag, element.get('varname_code')))

   count_error               = 0
   count_no_cmip7_equivalent = 0

   # Alternatively write directly a neat formatted XML file with all content in attributes for each variable:
   with open(request_overview_xml_filename_nf, 'w') as xml_file:
    xml_file.write('<cmip6_variables>\n')


    with open(request_overview_filename) as request_overview_file:
     next(request_overview_file)                                # Skip the first header line
     for line in request_overview_file:
      if line.strip() != '':
       # Reading the request-overview file data line by line (i.e. variable by variable):
       cmip6_table    = line[i0:i1].strip()
       cmip6_variable = line[i1:i2].strip()
       dimensions     = line[i2:i3].strip()
       long_name      = line[i3:i4].strip()
       unit           = line[i4:i5].strip()
       comment        = line[i5:  ].strip()

       if 'ifs  code name' in comment:
        model_component = 'ifs'
       elif 'tm5  code name' in comment:
        model_component = 'tm5'
       elif 'nemo code name' in comment:
        model_component = 'nemo'
       elif 'lpjg code name' in comment:
        model_component = 'lpjg'
       elif 'co2box code name' in comment:
        model_component = 'co2box'
       else:
        model_component = 'unknown'
        print('WARNING: Unknown model component.')

       # Abstract the grib code or the var name:
       varname_code = comment.split("code name = ", 1)[1].strip()
       varname_code = varname_code.split(" | ", 1)[0]
       varname_code = varname_code.split(", expression", 1)[0]

       if ' | ' in comment:
        if False: print('{:12} {:21} {:45} {:115} {:20} {}'.format(cmip6_table, cmip6_variable, dimensions, long_name, unit, comment))
        match = re.search(r' \| (.+?) ', comment)
        if match:
         other_component = match.group(1).strip()
       else:
        other_component = 'None'

       if 'expression' in comment:
        # Obtain the bare expression part:
        if ' | ' in comment:
         match = re.search(r'expression = (.+?) \| ', comment)
         if match:
          expression = match.group(1).strip()
        else:
         expression = comment.split("expression = ", 1)[1].strip()
       else:
        expression = 'None'

       # Convert all ifspar grib codes to a standard var<6-digit> code:
       expression = normalize_ecmwf_vars(expression)
       comment    = normalize_ecmwf_vars(comment)
       expression = replace_grib_with_ifs(expression, grib_to_ifs_short_name_map)
       comment    = replace_grib_with_ifs(comment   , grib_to_ifs_short_name_map)


       # Handle the issue with the less than (<) & greater than (>) symbols in th expressions in order to avoid invalid xml code:
       expression = expression.replace('&','&amp;')
       expression = expression.replace('<','&lt;')
       expression = expression.replace('>','&gt;')
       comment = comment.replace('&','&amp;')
       comment = comment.replace('<','&lt;')
       comment = comment.replace('>','&gt;')

       # With help of the grib_table.xml file find via the grib code the IFS shortnama:
       if model_component == "ifs":
        grib_code  = varname_code[:-4]
        grib_table = varname_code[-3:]
        xpath = './/variable[@grib_code="' + grib_code + '"]'
        for element in root_grib_table.findall(xpath):
         if element.get('grib_table') == grib_table:
          ifs_shortname = element.get('ifs_code_name')
          if ifs_shortname == '~': ifs_shortname = 'None'
         #expression    = element.get('')
         #print(' ifs_code_name: {:>3} {:3} {}'.format(grib_code, grib_table, ifs_shortname))
       else:
      ##if model_component == "tm5":
      ## # For ECE4 this variable comes from the M7 module from OpenIFS:
      ## ifs_shortname = 'ifsM7var'
      ##else:
         ifs_shortname = 'NotAnIFSvar'
       #expression    = 'NotAnIFSvar'
      #print(' ifs_code_name: {:>3} {:3} {:15} {}'.format(grib_code, grib_table, ifs_shortname, expression))


       map_xpath = './/variable[@physical_parameter_name="' + cmip6_variable + '"]'
       count = 0
       cmip7_compound_name = []
       for map_el in root_cmip6_cmip7_mapping.findall(map_xpath):
        if map_el.get('cmip6_table') == cmip6_table:
         cmip7_compound_name.append(map_el.get('cmip7_compound_name'))
         if count >= 1:
          count_error += 1
         #print(' Warning {:3}: More than one match ({} times) for CMIP6 - CMIP7 mapping for {:12} {:21} {}'.format(count_error, count, cmip6_table, cmip6_variable, cmip7_compound_name[:]))
         count += 1
       if count == 0:
        count_no_cmip7_equivalent += 1
        cmip7_compound_name.append('no-cmip7-equivalent-var-' + str(count_no_cmip7_equivalent))

       for compound_name in cmip7_compound_name:
        # Search once again through the CMIP6 - CMIP7 mapped XML now on the cmip7_compound_name in order to pick the desired attribute(s):
        # Here easily more metadata attributes from the CMIP6 - CMIP7 mapped XML can be added into the request-overview file if necessary.
        map_xpath_again = './/variable[@cmip7_compound_name="' + compound_name + '"]'
        cmip7_long_name      = 'None'
        cmip7_region         = 'None'
        cmip7_temporal_shape = 'None'
        for map_el_again in root_cmip6_cmip7_mapping.findall(map_xpath_again):
         cmip7_long_name       = map_el_again.get('long_name')
         cmip7_region          = map_el_again.get('region')
         cmip7_temporal_shape  = map_el_again.get('temporal_shape')

        xml_file.write('  <variable  cmip6_table={:12}' \
                                   ' cmip6_variable={:21}' \
                                   ' region={:10}' \
                                   ' temporal_shape={:26}' \
                                   ' cmip7_compound_name={:51}' \
                                   ' dimensions={:45} unit={:20}' \
                                   ' varname_code={:23}' \
                                   ' ifs_shortname={:16}' \
                                   ' model_component={:9}' \
                                   ' other_component={:9}' \
                                   ' cmip7_long_name={:131}' \
                                   ' long_name={:123}' \
                                   ' expression={:510}' \
                                   ' comment={:550}' \
                       ' >   </variable>\n' \
                       .format('"' +cmip6_table          + '"', \
                               '"' +cmip6_variable       + '"', \
                               '"' +cmip7_region         + '"', \
                               '"' +cmip7_temporal_shape + '"', \
                               '"' +compound_name        + '"', \
                               '"' +dimensions           + '"', \
                               '"' +unit                 + '"', \
                               '"' +varname_code         + '"', \
                               '"' +ifs_shortname        + '"', \
                               '"' +model_component      + '"', \
                               '"' +other_component      + '"', \
                               '"' +cmip7_long_name      + '"', \
                               '"' +long_name            + '"', \
                               '"' +expression           + '"', \
                               '"' +comment              + '"'))

     xml_file.write('</cmip6_variables>\n')


   # Test: Load the xml file:
   tree_main = ET.parse(request_overview_xml_filename_nf)
   root_main = tree_main.getroot()

   number_of_variables = 0
   for element in root_main.findall('.//variable'):
    number_of_variables += 1
   print(' The number of identified CMIP6 variables for EC-Earth3 is: {}.\n'.format(number_of_variables))

   print(' The script {} has finished, the produced files:\n  {}\n  {}\n  {}\n'.format(sys.argv[0], ifspar_xml_filename              \
                                                                                                  , request_overview_xml_filename    \
                                                                                                  , request_overview_xml_filename_nf))


if __name__ == '__main__':
    main()
