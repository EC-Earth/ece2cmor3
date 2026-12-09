#!/usr/bin/env python

# Call example:
#  ./recmorise-cmip6-to-cmip7.py -r -c config-file-recmorisation-desktop fx orog
#
# Or use one of these scripts:
#  ./recmorise-cmip6-to-cmip7.sh config-file-recmorisation-desktop
#  ./submit-at-hpc2020-recmorise-cmip6-to-cmip7.sh varlist_sorted config-file-recmorisation-desktop
#
# For usage instructions on hpc2020 for this submit script for parallel handling run the script without arguments:
#  ./submit-at-hpc2020-recmorise-cmip6-to-cmip7.sh

import cmor      # used for writing files
import iris      # used for reading files -- netCDF4 or xarray could be used here based on preference
import json
import os
import sys
import glob
import re
import argparse
import warnings
import cftime
import math
import numpy as np
import xml.etree.ElementTree as ET
from importlib.metadata import version
from os.path import expanduser
from pathlib import Path

import xarray as xr
error_message   = '\n Error:'                                  #        error   message
warning_message =   ' Warning:'                                #        warning message
error_message   = '\n \033[91m' + 'Error:'   + '\033[0m'       # Red    error   message
warning_message =   ' \033[93m' + 'Warning:' + '\033[0m'       # Yellow warning message

# suppress iris warning
iris.FUTURE.date_microseconds = True

def parse_args():
    """
    Parse command-line arguments
    """
    parser = argparse.ArgumentParser(
        description='Recmorise ECE3 CMIP6 cmorised data towards ECE3 CMIP7 cmorised data.'
    )
    # Posisional arguments
    parser.add_argument('configfile'          , metavar='config file'    , type=str                     , help='The recmorisation config file, for instance: config-file-recmorisation')
    parser.add_argument('table'               , metavar='cmip6_table'    , type=str                     , help='The CMIP6 table    of the variable to convert, for instance: Amon')
    parser.add_argument('var'                 , metavar='cmip6_variable' , type=str                     , help='The CMIP6 variable of the variable to convert, for instance: tas')
    # Optional input arguments
    parser.add_argument('-v', '--verbose'     , action='store_true'                                     , help="Verbose messaging (default off)")
    parser.add_argument('-d', '--debug'       , action='store_true'                                     , help="Debug   messaging (default off)")
    parser.add_argument('-e', '--stderr'      , action='store_true'                                     , help="Duplicate the basic message to the stderr (default off)")
    parser.add_argument('-l', '--filelocking' , action='store_true'                                     , help="HDF5 file locking (default False, which is often required on HPC platforms)")
    parser.add_argument('-o', '--omit'        , action='store_true'                                     , help="Omit the variables: 6hrPlevPt ta, ua & va (default False)")
    parser.add_argument('-t', '--tmpdir'      , metavar='tmpdir'         , type=str, default='./tmpdir' , help='Temporary directory [default: ./tmpdir]')
    parser.add_argument('-i', '--year1'       , metavar='year1'          , type=int, default=None       , help='The first year to process [default: None]')
    parser.add_argument('-j', '--year2'       , metavar='year2'          , type=int, default=None       , help='The last  year to process [default: None]')
    parser.add_argument('-s', '--splitmonth'  , action='store_true'                                     , help='Split output in monthly chuncks (default off)')
    # Optional input arguments for running additional tools:
    parser.add_argument('-r', '--repack'      , action='store_true'                                     , help='Include the cmip7repacking (default off)')
    parser.add_argument('-c', '--checks'      , action='store_true'                                     , help='Include various checks (check_cmip7_packing,compliance-checker,esvoc (default off)')
    return parser.parse_args()


def dimension_attribute(coordinates_file, selected_dimension, specified_attribute):
    if selected_dimension == 'time':
     return time_units                      # Using the global defined one
    else:
     for k, v in coordinates_file.items():
      for dim_name, dim_attribute_dict in v.items():
       if dim_name == selected_dimension:
        for dim_attribute_name, dim_attribute_value in dim_attribute_dict.items():
         if dim_attribute_name == specified_attribute:
          return dim_attribute_value


def print_dimension_attributes_with_values(coordinates_file, selected_dimension):
    for k, v in coordinates_file.items():
     for dim_name, dim_attribute_dict in v.items():
      if dim_name == selected_dimension:
       print('\n {}:'.format(dim_name))
       for dim_attribute_name, dim_attribute_value in dim_attribute_dict.items():
        print('  {:25}="{}"'.format(dim_attribute_name, dim_attribute_value))
       print()


def variable_attribute(variable_file, selected_variable, specified_attribute):
     for k, v in variable_file.items():
      for var_name, var_attribute_dict in v.items():
       if var_name == selected_variable:
        for var_attribute_name, var_attribute_value in var_attribute_dict.items():
         if var_attribute_name == specified_attribute:
          return var_attribute_value


def tweakedorder_dimensions(list_of_dimensions):
 if   list_of_dimensions in ['time', 'time1', 'time2', 'time3', 'time4'] : return  1  # Without time3 here it wordks as well for variables like Amon rsdt
 elif list_of_dimensions in ['latitude', 'gridlatitude']                 : return  4
 elif list_of_dimensions == 'longitude'                                  : return  5
 elif list_of_dimensions == 'basin'                                      : return  2
 else:                                                                     return  3  # The vertical coordinate has to be before the latitude & longitude


def add_dimension(var_cube, coordinates_file, dim, dim_standard_name):
    # Construct time coordinate in a way that we can update with points and bounds later
    if dim in ['time']:
     cmordim = cmor.axis(dim, \
                         units=dimension_attribute(coordinates_file, dim, 'units'))
    elif dim in ['time1', 'time2', 'time3', 'time4']:
     cmordim = cmor.axis(dim, \
                         units=dimension_attribute(coordinates_file, dim_standard_name, 'units'))
    elif dim in ['latitude', 'longitude', 'plev19', 'plev3', 'landuse', 'sdepth', 'depth_coord', 'gridlatitude', 'basin', 'osurf', 'iceband']:
     if debug:
      print('\nINFO 1 from add_dimension:\n{}'  .format(var_cube))
      print('\nINFO 2 from add_dimension:\n{}\n'.format(var_cube.coord(dim_standard_name)))
     cmordim = cmor.axis(dim,                                                           \
                         coord_vals =var_cube.coord(dim_standard_name).points,          \
                         cell_bounds=var_cube.coord(dim_standard_name).bounds,          \
                         units      =dimension_attribute(coordinates_file, dim, 'units'))
    elif dim in ['vegtype']:
     # change 20261208 to 'modelvegtype'
     cmordim = cmor.axis('modelvegtype', \
                         coord_vals = var_cube.coord(dimensions=1).points, \
                         units      = dimension_attribute(coordinates_file, dim, 'units'))
    elif dim in ['olevel']:
     cmordim = cmor.axis('depth_coord', \
                         coord_vals = var_cube.coord('depth').points, \
                         cell_bounds= var_cube.coord('depth').bounds,          \
                         units      = dimension_attribute(coordinates_file, 'depth_coord', 'units'))
    else:
     cmordim = None
    return cmordim


def add_ml_dim(var_cube, coordinates_file, ap_factor, b_factor, ps_factor, newAxes):
    cmip6_lev=var_cube.coord('atmosphere_hybrid_sigma_pressure_coordinate')

    ilev = cmor.axis('alternate_hybrid_sigma',
        length=len(cmip6_lev.points),
        units='1',
        coord_vals=cmip6_lev.points,
        cell_bounds=cmip6_lev.bounds)

    zfactor_id = cmor.zfactor(
        zaxis_id=ilev,
        axis_ids=[ilev, ],
        zfactor_name='ap',
        units='Pa',
        zfactor_values = ap_factor.data.mean(1),
        zfactor_bounds = ap_factor.data)

    zfactor_id = cmor.zfactor(
        zaxis_id=ilev,
        axis_ids=[ilev, ],
        zfactor_name='b',
        units='',
        zfactor_values = b_factor.data.mean(1),
        zfactor_bounds = b_factor.data)

    zfactor_id = cmor.zfactor(
        zaxis_id=ilev,
        axis_ids=newAxes,
        zfactor_name='ps1',
        units='Pa')
        # values are saved with cmor.write()

    return ilev,zfactor_id


def main():

    global verbose
    global debug
    global time_units

    args = parse_args()

    file_locking         = args.filelocking
    verbose              = args.verbose
    debug                = args.debug
    duplicate_for_stderr = args.stderr
    omit_variables       = args.omit
    tmpdir               = args.tmpdir
    year1                = args.year1
    year2                = args.year2
    splitmonth           = args.splitmonth
    config_filename      = args.configfile
    cmip6_table          = args.table
    cmip6_variable       = args.var
    repack               = args.repack
    checks               = args.checks

    if year1 and not year2: year2=year1
    if year2 and not year1: year1=year2
    if year1:
        if year1 > year2:
            print(' {} from {}: The starting year {} is later than the ending year {}\n'.format(error_message, sys.argv[0], year1, year2))
            sys.exit()

    if verbose:
        print(' The CMIP7 dreq python api version is: v{}'  .format(version('CMIP7_data_request_api')))
        print(' The CMOR       python api version is: v{}\n'.format(version('cmor'                  )))

    if file_locking:
     os.environ["HDF5_USE_FILE_LOCKING"] = "TRUE"
    else:
     os.environ["HDF5_USE_FILE_LOCKING"] = "FALSE"
    if verbose:
     print(' HDF5_USE_FILE_LOCKING = {}\n'.format(file_locking))

    if __name__ == "__main__": config = {}                                                                     # python config syntax
    if os.path.isfile(config_filename) == False:                                                               # Checking if the config file exists
     print(' {} The config file {} does not exist.\n'.format(error_message, config_filename))
     sys.exit()
    exec(open(config_filename).read(), config)                                                                 # Reading the config file

    # This function needs to be defined here after the name - main. Otherwise it will always take the default from the except case.
    def initialize_config_variable(config_variable_name, default_value):
        try:
         config_variable = config[config_variable_name]
         if verbose: print(' Taking for the config variable {:23} from the config file:   {}'.format(config_variable_name, config_variable))
        except:
         config_variable = default_value
         if verbose: print(' Taking for the config variable {:23} the predefined default: {}'.format(config_variable_name, config_variable))
        return config_variable

    cmip6_input_dir_name    = os.path.expanduser(initialize_config_variable('cmip6_input_dir_name' , '/scratch/nktr/test-data/CE42-test/'                          ))
    cmip7_output_dir_name   = os.path.expanduser(initialize_config_variable('cmip7_output_dir_name', '/scratch/nktr/cmorised-results/converted-to-cmip7/CE42-test/'))

    production_date_version = initialize_config_variable('production_date_version', 'v*'                   )   # In DRS
    experiment_id           = initialize_config_variable('experiment_id'          , 'esm-piControl'        )   # CMOR global attribute value (part of DRS)
    parent_experiment_id    = initialize_config_variable('parent_experiment_id'   , 'esm-piControl-spinup' )   # CMOR global attribute value
    branch_method           = initialize_config_variable('branch_method'          , 'standard'             )   # CMOR global attribute value
    branch_time_in_child    = initialize_config_variable('branch_time_in_child'   , 30.0                   )   # CMOR global attribute value
    branch_time_in_parent   = initialize_config_variable('branch_time_in_parent'  , 10800.0                )   # CMOR global attribute value
    calendar                = initialize_config_variable('calendar'               , 'proleptic_gregorian'  )   # CMOR global attribute value
    time_units              = initialize_config_variable('time_units'             , 'days since 1850-01-01')   # In writing the time units
    parent_time_units       = initialize_config_variable('parent_time_units'      , 'days since 1850-01-01')   # CMOR global attribute value
    ripf_r                  = initialize_config_variable('ripf_r'                 , 'r1'                   )   # CMOR global attribute value (part of DRS, via the ripf variable)
    ripf_i                  = initialize_config_variable('ripf_i'                 , 'i1'                   )   # CMOR global attribute value (part of DRS, via the ripf variable)
    ripf_p                  = initialize_config_variable('ripf_p'                 , 'p1'                   )   # CMOR global attribute value (part of DRS, via the ripf variable)
    ripf_f                  = initialize_config_variable('ripf_f'                 , 'f1'                   )   # CMOR global attribute value (part of DRS, via the ripf variable)
    cmip6_source_id         = initialize_config_variable('cmip6_source_id'        , 'EC-Earth3-ESM-1'      )   # The source_id used at CMIP6 cmorisation
    source_id               = initialize_config_variable('source_id'              , 'EC-Earth3-ESM-1-1'    )   # CMOR global attribute value (part of DRS)
    parent_source_id        = initialize_config_variable('parent_source_id'       , 'EC-Earth3-ESM-1-1'    )   # CMOR global attribute value
    institution_id          = initialize_config_variable('institution_id'         , 'EC-Earth-Consortium'  )   # CMOR global attribute value (part of DRS)
    license_id              = initialize_config_variable('license_id'             , 'CC-BY-4.0'            )   # CMOR global attribute value
    activity_id             = initialize_config_variable('activity_id'            , 'CMIP'                 )   # CMOR global attribute value (part of DRS)
    parent_activity_id      = initialize_config_variable('parent_activity_id'     , 'CMIP'                 )   # CMOR global attribute value
    if verbose: print()

    ripf                         = ripf_r + ripf_i + ripf_p + ripf_f
    drs_experiment_member        = 'CMIP6' + '/' + activity_id + '/' + institution_id + '/' + cmip6_source_id + '/' + experiment_id + '/' + ripf

    cmip7_cmor_tables_dir        = '../../resources/cmip7-cmor-tables/tables/'             # The cmor API allows only relative paths
    cmip7_cmor_tables_cvs_dir    = '../../resources/cmip7-cmor-tables/tables-cvs/'         # The cmor API allows only relative paths

    cmip7_cmip6_mapping_filename = './cmip7-variables-and-metadata-all.xml'                # Created by:  ../cmip7/cmip6-cmip7-variable-mapping.py -r v1.2.2.5

    # Prevent the CMOR Warning in case this directory is not existing yet:
    root_of_output_path = Path(cmip7_output_dir_name).parts[0] + Path(cmip7_output_dir_name).parts[1]
    if not os.path.isdir(root_of_output_path):
        print(" {} from {}: Can't create the ouput directory:\n  {}\n because the root directory  {}  does not exist.\n".format(error_message, sys.argv[0], cmip7_output_dir_name, root_of_output_path))
        sys.exit()
    os.makedirs(cmip7_output_dir_name, exist_ok=True)

    # Create the directory which will contain the varlists and the CMOR metadata json input files:
    os.makedirs(tmpdir, exist_ok=True)

    # Check if the file exists and is a file
    if not os.path.isfile(cmip7_cmip6_mapping_filename):
        print(' {} The file {:} does not exist, therefore first run:\n  ../cmip7/cmip6-cmip7-variable-mapping.py -r v1.2.2.5\n'.format(error_message, cmip7_cmip6_mapping_filename))
        sys.exit()

    # Load the XML file with the CMIP7 - CMIP6 mapping and all CMIP7 attributes:
    tree_cmip7_variables = ET.parse(cmip7_cmip6_mapping_filename)
    root_cmip7_variables = tree_cmip7_variables.getroot()

    # handle exceptions in CMIP7 - CMIP6 mapping tables
    if cmip6_table in ['day'] and cmip6_variable in ['ta','ua','va','hur','hus','wap','zg']:
        print(' Sorry, {} {:3} was saved on plev8 for CMIP6 but for CMIP7 this is requested on plev19'.format(cmip6_table, cmip6_variable))
        sys.exit()
    elif cmip6_table in ['Omon'] and cmip6_variable in ['soga','thetaoga']:
        print(" Sorry, {} {:3} can't be recmorised because the 3D fied was not saved in the CMIP6 output.".format(cmip6_table, cmip6_variable))
        sys.exit()
    elif cmip6_table == 'Eday'    and cmip6_variable in ['ta','ua','va','hus','wap','zg']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'day'       + '.' + cmip6_variable + '"]'
    elif cmip6_table == 'LPJGday' and cmip6_variable in ['mrsll','tsl','mrsol']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'Eday'      + '.' + cmip6_variable + '"]'
    elif cmip6_table == 'LPJGday' and cmip6_variable in ['mrro','mrsos','mrso']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'day'       + '.' + cmip6_variable + '"]'
    elif cmip6_table == 'LPJGmon' and cmip6_variable in ['evspsbl','fco2nat']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'Amon'      + '.' + cmip6_variable + '"]'
    elif cmip6_table == 'LPJGmon' and cmip6_variable in ['evspsblsoi','mrfso','mrros','mrro','mrso','mrsos','tran','tsl']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'Lmon'      + '.' + cmip6_variable + '"]'
    elif cmip6_table == 'LPJGmon' and cmip6_variable in ['evspsblpot','mrsll','mrsol','mrsosLut']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'Emon'      + '.' + cmip6_variable + '"]'
    elif cmip6_table == 'LPJGmon' and cmip6_variable in ['snc','snd','snw']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'LImon'     + '.' + cmip6_variable + '"]'
    elif cmip6_table == 'SImon'   and cmip6_variable in ['sfdsi']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'Omon'      + '.' + cmip6_variable + '"]'
    elif cmip6_table == 'Omon'   and cmip6_variable in ['hfx','hfy']:
        xpath_expression = './/variable[@cmip6_compound_name="' + 'Omon'      + '.' + cmip6_variable + 'int"]'
    elif cmip6_table == '3hr'    and cmip6_variable in ['uas','vas']:
        xpath_expression = './/variable[@cmip6_compound_name="' + '3hrPt'     + '.' + cmip6_variable + '"]'
    else:
        xpath_expression = './/variable[@cmip6_compound_name="' + cmip6_table + '.' + cmip6_variable + '"]'
        # For plev3 cases like: ta_tpt-p3-hxy-air, ua_tpt-p3-hxy-air & va_tpt-p3-hxy-air
        if cmip6_table in ['6hrPlevPt'] and cmip6_variable in ['ta','ua', 'va']:
            if omit_variables:
             print(' {} The omit_variables option is active, therefore omitting {} {}'.format(warning_message, cmip6_table, cmip6_variable))
             sys.exit()

    match = False
    for element in root_cmip7_variables.findall(xpath_expression):
        match = True
        cmip7_compound_name   = element.get('cmip7_compound_name')
        branded_variable_name = element.get('branded_variable_name')
        cmip7_units           = element.get('units')
        cmip7_frequency       = element.get('frequency')
        cmip7_region          = element.get('region')
        cmip7_realm           = re.sub(r'\..*','', element.get('cmip7_compound_name'))
        cmip7_out_name        = element.get('out_name')
        cmip7_dimensions      = element.get('dimensions').split()
        cmip7_long_name       = element.get('long_name')
        if verbose:
            print(' {:12} {:18}  ==>  cmip7_compound_name={:50} branded_variable_name={:40} units={:20} frequency={:10} region={:15} realm={:15} long_name={}'.format( \
                    cmip6_table                , \
                    cmip6_variable             , \
                    '"' + cmip7_compound_name   + '"', \
                    '"' + branded_variable_name + '"', \
                    '"' + cmip7_units           + '"', \
                    '"' + cmip7_frequency       + '"', \
                    '"' + cmip7_region          + '"', \
                    '"' + cmip7_realm           + '"', \
                    '"' + cmip7_long_name       + '"'))
        else:
            print(' {:12} {:18}  ==>  cmip7_compound_name={:50} branded_variable_name={:36} units={:15} long_name={}'.format( \
                    cmip6_table                , \
                    cmip6_variable             , \
                    '"' + cmip7_compound_name   + '"', \
                    '"' + branded_variable_name + '"', \
                    '"' + cmip7_units           + '"', \
                    '"' + cmip7_long_name       + '"'))
        # Also write this to the stderr output:
        if duplicate_for_stderr:
         sys.stderr.write(' {:12} {:18}  ==>  cmip7_compound_name={:50} branded_variable_name={:36} units={:15} long_name={}\n'.format( \
                     cmip6_table                , \
                     cmip6_variable             , \
                     '"' + cmip7_compound_name   + '"', \
                     '"' + branded_variable_name + '"', \
                     '"' + cmip7_units           + '"', \
                     '"' + cmip7_long_name       + '"'))

    else: # The for-else:
        if not match:
         print(' Sorry, no CMIP7 equivalent for: {:12} {}'.format(cmip6_table, cmip6_variable))
         sys.exit()

    # processing model level output ?
    if cmip6_table in ['6hrLev']:
        ml = True
        # !!! processing ML only works safely with single year !!!
        if not year1 or year1!=year2:
            sys.exit(' {} Model level output can only be processed 1 chunk at a time, add "--year1 YYYY" and relaunch\n'.format(error_message))
        chunk_to_process = f'_*_{year1}*'
    else:
        ml = False
        chunk_to_process = '_*'

    # Set the CMIP6 grid label for the CMIP6 DRS:
    if   cmip6_variable in ['co2s', 'co2mass']:
        cmip6_grid_label = 'gm'
    elif cmip6_variable in ['siconca']:
        cmip6_grid_label = 'gr'
    elif cmip7_realm    in ['ocean', 'seaIce', 'ocnBgchem']:
        cmip6_grid_label = 'gn'
    elif cmip7_realm    in ['landIce'] and cmip6_table != 'LPJGmon':
        cmip6_grid_label = 'gn'
        print(f'Stop: {cmip6_variable} from PISM bot defined yet.')
        sys.exit()
    else:
        cmip6_grid_label = 'gr'

    # Set the nominal_resolution for CMIP7:
    if   cmip6_variable in ['co2s', 'co2mass']:
        nominal_resolution = '10000 km'
    elif cmip7_realm    in ['landIce'] and cmip6_table != 'LPJGmon':
        nominal_resolution = '5 km'
    else:
        nominal_resolution = '100 km'

    # Load all existing data of the considered variable as a single iris cube:
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        cmip6_file_path_and_name = cmip6_input_dir_name + drs_experiment_member   + '/' \
                                                        + cmip6_table             + '/' \
                                                        + cmip6_variable          + '/' \
                                                        + cmip6_grid_label        + '/' \
                                                        + production_date_version + '/' \
                                                        + cmip6_variable + chunk_to_process + '.nc'

        matched_cmip6_files = glob.glob(cmip6_file_path_and_name)
        number_of_matched_cmip6_files = len(matched_cmip6_files)
        if number_of_matched_cmip6_files == 0:
            sys.exit(' {} No files found for {}\n'.format(error_message, cmip6_file_path_and_name))
        else:
            cubelist = iris.load(matched_cmip6_files)
            if verbose:
                print('\n The files detected for this time interval are:')
                for matched_cmip6_file in matched_cmip6_files:
                    print('  {}'.format(matched_cmip6_file))
                print()

        # strip attributes, this is needed for concatenation
        for i in cubelist:
            i.attributes = {}
            if ml:
                for j in i.coords(): j.attributes = {}

        if not ml:
            try:
                var_cube_all = cubelist.concatenate_cube()

            except:
                if verbose: print(' Problem with lon/lat, so use the lon/lat from the first file.')
                for i in cubelist[1:]:
                    for dim_coord in ['longitude','latitude']:
                        i.coord(dim_coord).points = cubelist[0].coord(dim_coord).points
                        i.coord(dim_coord).bounds = cubelist[0].coord(dim_coord).bounds
                var_cube_all = cubelist.concatenate_cube()
        else:
            var_cube_all = cubelist.extract_cube(cmip6_variable)
            try:
                ap_factor    = cubelist.extract_cube('vertical coordinate formula term: ap(k+1/2)')
                b_factor     = cubelist.extract_cube('vertical coordinate formula term: b(k+1/2)')
                ps_factor    = cubelist.extract_cube('ps')
            except:
                ml = False

    # Set the CMIP7 grid label for the CMIP7 DRS:
    if   cmip6_variable in ['co2s', 'co2mass']:
        cmip7_grid_label = 'g190'
    elif cmip6_variable in ['siconca']:
        cmip7_grid_label = 'g114'
    elif cmip7_realm    in ['ocean', 'seaIce', 'ocnBgchem']:
        # catch case with horizontal means (= 1-d grid)
        try:
            first_lon_point = cubelist[0].coord('longitude').points[0][0]
            first_lat_point = cubelist[0].coord('latitude') .points[0][0]
            if verbose:
             first_lon_bounds = cubelist[0].coord('longitude').bounds[0][0]
             first_lat_bounds = cubelist[0].coord('latitude') .bounds[0][0]
             print(' First lon, lat point:  {}, {}'  .format(first_lon_point , first_lat_point ))
             print(' First lon, lat bounds: {}, {}\n'.format(first_lon_bounds, first_lat_bounds))
            accepted_error = 1e-6
            if   abs( 72.5              - first_lon_point) < accepted_error and \
                 abs(-78.39350128173828 - first_lat_point) < accepted_error:
             cmip7_grid_label = 'g102'                                            # The mass or T grid
            elif abs( 73.0              - first_lon_point) < accepted_error and \
                 abs(-78.39350128173828 - first_lat_point) < accepted_error:
             cmip7_grid_label = 'g103'                                            # The staggered x-velocity grid
            elif abs( 72.5              - first_lon_point) < accepted_error and \
                 abs(-78.29248046875    - first_lat_point) < accepted_error:
             cmip7_grid_label = 'g104'                                            # The staggered y-velocity grid
            else:
             print('{} Problem in detecting the correct ORCA1 grid, a dummy g999 label is assigned.'.format(error_message))
             cmip7_grid_label = 'g999'           # A dummy grid_label
        except:
             # horizontal means of any kind
             cmip7_grid_label = 'g102'           # The mass or T grid
    elif cmip7_realm    in ['landIce'] and cmip6_table != 'LPJGmon':
        cmip7_grid_label = 'g185'
    else:
        cmip7_grid_label = 'g114'

    # loop over chunks of given length
    if 'yr' in cmip6_table or 'fx' in cmip6_table:
        tsteps_per_year = 1
    elif 'mon' in cmip6_table:
        tsteps_per_year = 12
    elif 'day' in cmip6_table:
        tsteps_per_year = 365.25
    elif '6h' in cmip6_table:
        tsteps_per_year = 365.25 * 4
    elif '3h' in cmip6_table:
        tsteps_per_year = 365.25 * 8
    else:
        print(' Stop: unknown timestep of {}'.format(cmip6_table))
        sys.exit()

    # use NEMO 3-d grid to dimension the output
    # 7 years with monthly means results in ~1 GB
    grdpts = math.prod(var_cube_all.shape[-2:])
    if var_cube_all.ndim <=3:
        nlevs = 1
    else:
        nlevs = var_cube_all.shape[1]
    nyears = int((12*75*362*262)/(nlevs*grdpts*tsteps_per_year) * 7)
    # select 1, 5, or multiple of 10 yrs (up to 50 yrs)
    if   nyears < 5:
         nyears = 1
    elif nyears < 10:
         nyears = 5
    elif nyears < 20:
         nyears = 10
    elif nyears < 50:
         nyears = 20
    else:
         nyears = 50
    if verbose:
        print(' Output will be saved in files with maximum {} years in each'.format(nyears))

    if not 'fx' in cmip6_table:
        time_axis = var_cube_all.coord('time').units.num2date(var_cube_all.coord('time').points)
        first_year = int(time_axis[0].strftime("%Y"))
        last_year  = int(time_axis[-1].strftime("%Y"))
    else:
        first_year = 1
        last_year = 1

    if splitmonth:
        if not year1 or year1!=year2:
            sys.exit(' {} Splitmonth only works with a single year, add "--year1 YYYY" and relaunch\n'.format(error_message))
        y = year1
        time_range = range(1,13)
    else:
        # avoid that the last year of scenarios becomes a single-year orphan when files are
        # bundled to multi-year files (e.g. monthly means)
        if 'scen7' in experiment_id and nyears>1:
            time_range = range(int(first_year/nyears)*nyears+1,last_year+1,nyears)
        else:
            time_range = range(int(first_year/nyears)*nyears,last_year+1,nyears)

    for t_idx in time_range:
        if 'fx' in cmip6_table:
            var_cube = var_cube_all
        else:
            if splitmonth:
                m=t_idx
                time1=cftime.datetime(y,m,1)
                if m<12:
                    time2=cftime.datetime(y,m+1,1)
                else:
                    time2=cftime.datetime(y+1,1,1)
            else:
                y=t_idx
                if year1:
                    if max(y,year1)>min(y+nyears,year2): continue
                    time1=cftime.datetime(max(y,year1),1,1)
                    time2=cftime.datetime(min(y+nyears,year2+1),1,1)
                else:
                    time1=cftime.datetime(y,1,1)
                    time2=cftime.datetime(min(y+nyears,last_year+1),1,1)

            if verbose: print(' Process time chunk from {} to {}'.format(time1, time2))
            var_cube = var_cube_all.extract(iris.Constraint(time=lambda cell: time1<= cell.point <time2))

        # shift time axis by 0.5 days for yrPt variables
        if ( cmip7_realm=='land' and cmip7_frequency=='yr' and 'tpt' in cmip7_compound_name):
            if verbose: print(' Shift timeaxis by 0.5 days')
            var_cube.coord('time').points = var_cube.coord('time').points+.5

        # Initiate CMOR:
        cmor.setup(inpath=cmip7_cmor_tables_dir, netcdf_file_action=cmor.CMOR_REPLACE)

        DATASET_INFO = {
            "_AXIS_ENTRY_FILE"           : cmip7_cmor_tables_dir + 'CMIP7_coordinate.json',
            "_FORMULA_VAR_FILE"          : cmip7_cmor_tables_dir + 'CMIP7_formula_terms.json',
            "_cmip7_option"              : 1,
            "_controlled_vocabulary_file": cmip7_cmor_tables_cvs_dir + 'cmor-cvs.json',
            "activity_id"                : activity_id,
            "branch_method"              : branch_method,
            "branch_time_in_child"       : branch_time_in_child,
            "branch_time_in_parent"      : branch_time_in_parent,
            "calendar"                   : calendar,
            "drs_specs"                  : "MIP-DRS7",
           #"data_specs_version"         : "MIP-DS7.0.0.0",                       # Seems not required from the CMOR side: because this is the default
            "experiment_id"              : experiment_id,
            "forcing_index"              : ripf_f,
           #"grid"                       : "N96",                                 # Seems not required from the CMOR side: attribute not written when left out here
            "grid_label"                 : cmip7_grid_label,
            "initialization_index"       : ripf_i,
            "institution_id"             : institution_id,
            "license_id"                 : license_id,
            "nominal_resolution"         : nominal_resolution,
            "outpath"                    : cmip7_output_dir_name,
            "parent_mip_era"             : "CMIP7",
            "parent_time_units"          : parent_time_units,
            "parent_activity_id"         : parent_activity_id,
            "parent_source_id"           : parent_source_id,
            "parent_experiment_id"       : parent_experiment_id,
            "parent_variant_label"       : ripf,
            "physics_index"              : ripf_p,
            "realization_index"          : ripf_r,
            "source_id"                  : source_id,
            "tracking_prefix"            : "hdl:21.14107",                        # check
           #"host_collection"            : "CMIP7",                               # Seems not required from the CMOR side: attribute not written when left out here
           #"archive_id"                 : "WCRP",                                # Seems not required from the CMOR side: attribute not written when left out here
           #"mip_era"                    : "CMIP7",                               # Seems not required from the CMOR side: because this is the default
            "frequency"                  : cmip7_frequency,
            "region"                     : cmip7_region
        }

        cmor_table_of_selected_realm = 'CMIP7_{}.json'.format(cmip7_realm)

        # Load the file with the CMIP7 coordinates (with the coordinate units):
        with open(cmip7_cmor_tables_dir + cmor_table_of_selected_realm, 'r') as file:
            cmip7_cmor_table_with_var = json.load(file)

        # Load the file with the CMIP7 coordinates (with the coordinate units):
        with open(cmip7_cmor_tables_dir + 'CMIP7_coordinate.json', 'r') as file:
            cmip7_coordinates = json.load(file)

        sorted_cmip7_dimensions = sorted(cmip7_dimensions, key=tweakedorder_dimensions)

        no_time_dimension = True
        for var_dimension in sorted_cmip7_dimensions:
            if var_dimension in ['time', 'time1', 'time2', 'time3', 'time4']:
                no_time_dimension = False
        if verbose:
            if no_time_dimension:
                print('\n This variable has no time dimension.\n')

        # Looking around in the CMIP7 coordinates of the considered variable:
        if debug:
            print('\n The dimensions: {}'.format(sorted_cmip7_dimensions))
            for var_dimension in sorted_cmip7_dimensions:
                if var_dimension not in ['time', 'longitude', 'latitude']:
                    print_dimension_attributes_with_values(cmip7_coordinates, var_dimension)

        if 'deltasigt' in sorted_cmip7_dimensions:
            sorted_cmip7_dimensions.remove('deltasigt') # Remove a vertical coorinate for mlotst_tavg-u-hxy-sea

        variable_file_label = '{}-{}-{}'.format(cmip7_compound_name, experiment_id, ripf)
        dataset_info_file = '{}/{}-input.json'.format(tmpdir, variable_file_label)
        with open(dataset_info_file, 'w') as fh:
            json.dump(DATASET_INFO, fh, indent=2)

        cmor.dataset_json(dataset_info_file)

        cmor.load_table(cmor_table_of_selected_realm)



        # Define the CMOR variable object
        variable_attrib = variable_attribute(cmip7_cmor_table_with_var, branded_variable_name, 'positive')

        # In case of the ocean grid:
        if cmip7_realm in ['ocean', 'seaIce', 'ocnBgchem'] and \
        'longitude' in sorted_cmip7_dimensions             and \
        'latitude'  in sorted_cmip7_dimensions:
            orca_grid_case = True
            if cmip6_variable in ['siconca']:
                orca_grid_case = False
        else:
            orca_grid_case = False

        if orca_grid_case:
            if   'time'  in sorted_cmip7_dimensions:
                name_time_dim = 'time'
            elif 'time1' in sorted_cmip7_dimensions:
                name_time_dim = 'time1'
            elif 'time2' in sorted_cmip7_dimensions:
                name_time_dim = 'time2'
            elif 'time3' in sorted_cmip7_dimensions:
                name_time_dim = 'time3'
            elif 'time4' in sorted_cmip7_dimensions:
                name_time_dim = 'time4'
            else:
                name_time_dim = None
                if verbose:
                 print('\n No time dimension for ORCA grid case.\n')

            if not no_time_dimension:
                dim_standard_name = dimension_attribute(cmip7_coordinates, name_time_dim, 'standard_name')
                time_axis_id = add_dimension(var_cube, cmip7_coordinates, name_time_dim, dim_standard_name)

            vertical_ocean_coordinate = False
            # ORCA cases without a time dimension are not covered yet:
            if len(sorted_cmip7_dimensions) >= 2:
                for dimension in sorted_cmip7_dimensions:
                    if dimension not in [name_time_dim, 'longitude', 'latitude', 'osurf', 'depth100m', 'gridlatitude', 'basin']:
                        vertical_ocean_coordinate = True
                        dim_standard_name = dimension_attribute(cmip7_coordinates, dimension, 'standard_name')
                        vertical_dim_id = add_dimension(var_cube, cmip7_coordinates, dimension, dim_standard_name)
                        if verbose:
                            print('\n The vertical ocean coordinate {} has a standard_name="{}".\n Note that currently depth_coord is used instead of the ocean coordinate name.\n'.format(dimension, dim_standard_name))

                # Here load the grids table to set up x and y axes and the lat-long grid:
                cmor.load_table('CMIP7_grids.json')

                y_axis_id = cmor.axis(table_entry='j_index',coord_vals=np.arange(292),units="1")
                x_axis_id = cmor.axis(table_entry='i_index',coord_vals=np.arange(362),units="1")
                grid_id   = cmor.grid(axis_ids=[y_axis_id, x_axis_id],
                                    latitude=var_cube.coord('latitude').points,
                                    longitude=var_cube.coord('longitude').points,
                                    latitude_vertices=var_cube.coord('latitude').bounds,
                                    longitude_vertices=var_cube.coord('longitude').bounds)

                # Load again the realm table of the variable:
                cmor.load_table(cmor_table_of_selected_realm)
                if no_time_dimension:
                    if vertical_ocean_coordinate:
                        cmorvar = cmor.variable(branded_variable_name, cmip7_units, axis_ids=[              vertical_dim_id, grid_id], positive=variable_attrib)
                    else:
                        cmorvar = cmor.variable(branded_variable_name, cmip7_units, axis_ids=[                               grid_id], positive=variable_attrib)
                else:
                    if vertical_ocean_coordinate:
                        cmorvar = cmor.variable(branded_variable_name, cmip7_units, axis_ids=[time_axis_id, vertical_dim_id, grid_id], positive=variable_attrib)
                    else:
                        cmorvar = cmor.variable(branded_variable_name, cmip7_units, axis_ids=[time_axis_id,                  grid_id], positive=variable_attrib)
        else:

            # Define the CMOR variable object

            cmoraxes = []
            if verbose: print('\n Dimensions:')
            for iax,dimension in enumerate(sorted_cmip7_dimensions):
                dim_standard_name = dimension_attribute(cmip7_coordinates, dimension, 'standard_name')
                if verbose:
                    print('  {:15} dimension with standard_name="{}"'.format(dimension, dim_standard_name))
                if dimension != 'alevel':
                    cmordim = add_dimension(var_cube, cmip7_coordinates, dimension, dim_standard_name)
                else:
                    # lev will be added later
                    cmordim=None
                    iaxML = iax
                if cmordim is not None:
                    cmoraxes.append(cmordim)
            if verbose: print()

            # add ML axis after time,lat,lon axes have been defined
            if ml:
                cmordim,zfactor_id = add_ml_dim(var_cube, cmip7_coordinates, ap_factor, b_factor, ps_factor, cmoraxes)
                cmoraxes.insert(iaxML,cmordim)

            cmorvar = cmor.variable(branded_variable_name, cmip7_units, cmoraxes, positive=variable_attrib)


        # Apply cell measures
        with open(cmip7_cmor_tables_dir + 'CMIP7_cell_measures.json') as fh:
            cell_measures = json.load(fh)
        value_cell_measures = cell_measures['cell_measures'][cmip7_compound_name]
        cmor.set_variable_attribute(cmorvar, 'cell_measures', 'c', value_cell_measures)

        # Override long names if necessary
        with open(cmip7_cmor_tables_dir + 'CMIP7_long_name_overrides.json') as fh:
            long_name_overrides = json.load(fh)
        if cmip7_compound_name in long_name_overrides['long_name_overrides']:
            new_value_long_name = long_name_overrides['long_name_overrides'][cmip7_compound_name]
            cmor.set_variable_attribute(cmorvar, 'long_name', 'c', new_value_long_name)


        # Slice up data into N time record chunks and push through CMOR.write
        if not no_time_dimension:
            N = max(1,min(64,int(75/nlevs*10/12)*12))
            if verbose:
                print(' Chunksize for time record: {}'.format(N))
            ntimes = len(var_cube.coord('time').points)
            for i in range(0, ntimes, N):
                s = slice(i, i+N)
                cube_slice = var_cube[s]
                cmor.write(cmorvar, cube_slice.data, time_vals=cube_slice.coord('time').points
                                                   , time_bnds=cube_slice.coord('time').bounds)
                if ml:
                    cmor.write(zfactor_id,ps_factor[s].data,time_vals=cube_slice.coord('time').points,store_with=cmorvar)
        else:
            cmor.write(cmorvar, var_cube.data)

        # Close the file (sorts the full naming)
        fname = cmor.close(cmorvar, file_name=True)
        if verbose:
            print('\n View result with:\n  ncview {}\n'.format(fname))


        # Fix lon/lat bnds for co2box model
        if branded_variable_name == 'co2_tavg-h2m-hxy-u':
            print('\n Fix lon/lat bounds in {}\n'.format(fname))
            x = xr.open_mfdataset(fname)
            x.lat_bnds[0,:] = [-90,90]
            x.lon_bnds[0,:] = [-180,180]

            for d in x.coords:
                x[d].encoding['_FillValue'] = None
                try:
                    db = x[d].bounds
                    x[db].encoding['_FillValue'] = None
                except:
                    pass

            x.to_netcdf(fname+'-fixbnds')
            x.close()
            os.rename(fname+'-fixbnds',fname)


        # 
        time_label = re.sub(r'.*_', '', fname).replace('.nc', '')
        variable_file_label = variable_file_label + '-' + time_label

        log_dir = tmpdir + '/log-files/'
        if repack:
         # Call the cmip7repack and create its log file:
         logdir_repack  = log_dir + 'repack'
         logfile_repack = '{}/{}.log'.format(logdir_repack, variable_file_label)
         os.makedirs(logdir_repack, exist_ok=True)
         command_repack = 'cmip7repack -o -z 4 ' + fname + ' > ' + logfile_repack
         os.system(command_repack)

        if checks:
         # Call the check_cmip7_packing and create its log file:
         logdir_repack_check  = log_dir + 'repack-check'
         logfile_repack_check = '{}/{}.log'.format(logdir_repack_check, variable_file_label)
         os.makedirs(logdir_repack_check, exist_ok=True)
         command_repack_check = 'check_cmip7_packing ' + fname + ' > ' + logfile_repack_check
         os.system(command_repack_check)

        if checks:
         # Call the compliance-checker and create its log file:
         logdir_compliance_checker  = log_dir + 'compliance-checker'
         logfile_compliance_checker = '{}/{}.log'.format(logdir_compliance_checker, variable_file_label)
         os.makedirs(logdir_compliance_checker, exist_ok=True)
         logdir_compliance_checker_run  = log_dir + 'compliance-checker-run'
         logfile_compliance_checker_run = '{}/{}.log'.format(logdir_compliance_checker_run, variable_file_label)
         os.makedirs(logdir_compliance_checker_run, exist_ok=True)
         command_compliance_checker = 'compliance-checker -t wcrp_cmip7:1.0 -f text -v -o ' + logfile_compliance_checker + ' ' + fname + ' 2> ' + logfile_compliance_checker_run
         os.system(command_compliance_checker)

        if checks:
         # Call the esgvoc ncattvalid and create its log file:
         logdir_esgvoc_ncattvalid  = log_dir + 'esgvoc-ncattvalid'
         logfile_esgvoc_ncattvalid = '{}/{}.log'.format(logdir_esgvoc_ncattvalid, variable_file_label)
         os.makedirs(logdir_esgvoc_ncattvalid, exist_ok=True)
         command_esgvoc_ncattvalid = ' ncdump -h ' + fname + ' | esgvoc ncattvalid cmip7 --verbose > ' + logfile_esgvoc_ncattvalid
         os.system(command_esgvoc_ncattvalid)

if __name__ == '__main__':
    main()
