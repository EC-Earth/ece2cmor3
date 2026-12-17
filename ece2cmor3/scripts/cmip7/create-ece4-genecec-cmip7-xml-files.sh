#!/usr/bin/env bash

# ECE4 genecec-cmip7:

if [ "$#" -eq 1 ]; then

  version=$1

  data_request_version=v1.2.2.6

  data_request_version_manual_edit=v1.2.2.5
  # This data_request_version_manual_edit refers to the (possibly fresh) manually edited files in the directory:
  #  xml-files/cmip7-request-v1.2.*-all-full-*identified-freq-mc-prio.xml

  # When setting request_update = True the manual edits from the data_request_version_manual_edit version
  # will be read and loaded. The resulting data_request_version files will be synced into the xml-files/
  # directory and will be git-added. These files are necessary for the case when request_update is False,
  # but they will lack when a new CMIP7 data request is used. The request_update default value is False:
  request_update=false   # Default
 #request_update=true    # When a new CMIP7 data request is used for the first time

  # Requesting the variables for all experiments and for all priority levels (which creates an XML file which contains all CMIP7 variables including
  # the highest encountered priority for each variable):
  ./cmip7-request.py --all_opportunities --priority_cutoff low ${data_request_version} > cmip7-request.log
  mv -f cmip7-request.log cmip7-request-${data_request_version}-all/

  log_file=cmip7-request-${data_request_version}-all/cmip7-request-${data_request_version}-all.log
  xml_file=cmip7-request-${data_request_version}-all/cmip7-request-${data_request_version}-all-priority-ordered.xml

  grep '    adjusted'                  ${log_file}                                             | wc  # = 1816 occurences
  grep 'Different priorities detected' ${log_file}                                             | wc  # = 3517 occurences
  grep 'Different priorities detected' ${log_file} | tr -s ' ' | cut -d ' ' -f 9 | sort | uniq | wc  # =  224 occurences
  grep 'Priority adjusted from'        ${log_file} | tr -s ' ' | cut -d ' ' -f 9 | sort | uniq | wc  # =   52 occurences

  # The searches for establishing the iterate lists for the realm & cmip6_table ordering in the cmip7-request.py script code:
  grep -e 'cmip7_compound_name=' ${xml_file} | sed -e 's/.*cmip7_compound_name="//' -e 's/\..*physical_parameter_name.*//' | sort | uniq                                           | tr '\n' ',' | sed -e 's/,/", "/g' -e 's/, "$/\n/' -e 's/^/\n"/'
  grep -e 'cmip6_table='         ${xml_file} | sed -e 's/.*cmip6_table=//'          -e 's/ .*physical_parameter_name.*//'  | sort | uniq | grep fx                                 | tr '\n' ',' | sed -e 's/,/, /g'   -e 's/$/ \\\n/'
  grep -e 'cmip6_table='         ${xml_file} | sed -e 's/.*cmip6_table=//'          -e 's/ .*physical_parameter_name.*//'  | sort | uniq | grep hr                                 | tr '\n' ',' | sed -e 's/,/, /g'   -e 's/$/ \\\n/'
  grep -e 'cmip6_table='         ${xml_file} | sed -e 's/.*cmip6_table=//'          -e 's/ .*physical_parameter_name.*//'  | sort | uniq | grep day                                | tr '\n' ',' | sed -e 's/,/, /g'   -e 's/$/ \\\n/'
  grep -e 'cmip6_table='         ${xml_file} | sed -e 's/.*cmip6_table=//'          -e 's/ .*physical_parameter_name.*//'  | sort | uniq | grep mon                                | tr '\n' ',' | sed -e 's/,/, /g'   -e 's/$/ \\\n/'
  grep -e 'cmip6_table='         ${xml_file} | sed -e 's/.*cmip6_table=//'          -e 's/ .*physical_parameter_name.*//'  | sort | uniq | grep yr                                 | tr '\n' ',' | sed -e 's/,/, /g'   -e 's/$/ \\\n/'
  grep -e 'cmip6_table='         ${xml_file} | sed -e 's/.*cmip6_table=//'          -e 's/ .*physical_parameter_name.*//'  | sort | uniq | grep -v -e fx -e hr -e day -e mon -e yr | tr '\n' ',' | sed -e 's/,/, /g'   -e 's/$/ \\\n/'

  # Independent of other genecec-cmip7 generated files:
  ./convert-grib-table-to-xml.py xml-files/genecec-cmip7/grib-table.xml

  # Independent of other genecec-cmip7 generated files:
  ./create-basic-ecearth4-cmip7-xios-configuration-file.py config-create-basic-ecearth4-cmip7-xios-configuration-file

  # Independent of other genecec-cmip7 generated files:
  ./scan-xios-xml-elementtree-structure.py > scan.log
  mkdir -p archive/log-files/${version}/
  mv -f scan.log archive/log-files/${version}/

  # Independent of other genecec-cmip7 generated files:
  ./cmip6-cmip7-variable-mapping.py -r ${data_request_version}

  # Depending on the genecec-cmip7 input files:
  #  xml-files/genecec-cmip7/grib-table.xml
  #  xml-files/genecec-cmip7/cmip7-variables-and-metadata-all.xml
  #  request-overview-cmip6-pextra-all-ECE3-CC.txt  (in repository, actually a genecec cmip6 file)
  # The latter request-overview file equals:
  diff ~/cmorize/control-output-files/output-control-files-v462/cmip6-pextra/test-all-ece-mip-variables/request-overview-all-including-EC-EARTH-CC-preferences.txt request-overview-cmip6-pextra-all-ECE3-CC.txt
  ./convert-request-overview-to-xml.py request-overview-cmip6-pextra-all-ECE3-CC.txt

  # From the ${request_overview_xml_file} easily the file with the 238 ECE3 CMIP6 table-variable combinations can be extracted which are
  # not requested by the CMIP7 request:
  request_overview_xml_file=./xml-files/genecec-cmip7/request-overview-cmip6-pextra-all-ECE3-CC-neat-formatted.xml
  non_requested_cmip7_file=xml-files/ece3-cmip6-identified-variables-not-requested-by-cmip7.xml
  non_requested_cmip7_ordered_file=xml-files/ece3-cmip6-identified-variables-not-requested-by-cmip7-component-ordered.xml
  grep -e cmip6_variables -e no-cmip7-equivalent-var- ${request_overview_xml_file}                                                  >  ${non_requested_cmip7_file}
  sed -i -e 's/region="None"     temporal_shape="None"                     //' -e 's/                     dimensions=/dimensions=/'    ${non_requested_cmip7_file}
  sed -i -e 's/cmip7_long_name="None"\s\{3,\}//'                                                                                       ${non_requested_cmip7_file}
  # The same, but the file is sorted on ECE3 model component:
  echo '<cmip6_variables>'                                                                                                          >  ${non_requested_cmip7_ordered_file}
  grep -e 'no-cmip7-equivalent-var-' ${request_overview_xml_file} | grep -e 'model_component="ifs"'                                 >> ${non_requested_cmip7_ordered_file}
  grep -e 'no-cmip7-equivalent-var-' ${request_overview_xml_file} | grep -e 'model_component="nemo"'                                >> ${non_requested_cmip7_ordered_file}
  grep -e 'no-cmip7-equivalent-var-' ${request_overview_xml_file} | grep -e 'model_component="lpjg"'                                >> ${non_requested_cmip7_ordered_file}
  grep -e 'no-cmip7-equivalent-var-' ${request_overview_xml_file} | grep -e 'model_component="tm5"'                                 >> ${non_requested_cmip7_ordered_file}
  grep -e 'no-cmip7-equivalent-var-' ${request_overview_xml_file} | grep -e 'model_component="co2box"'                              >> ${non_requested_cmip7_ordered_file}
  echo '</cmip6_variables>'                                                                                                         >> ${non_requested_cmip7_ordered_file}
  sed -i -e 's/region="None"     temporal_shape="None"                     //' -e 's/                     dimensions=/dimensions=/'    ${non_requested_cmip7_ordered_file}
  sed -i -e 's/cmip7_long_name="None"\s\{3,\}//'                                                                                       ${non_requested_cmip7_ordered_file}
  # Note that \s\{3,\} matches a pattern which will substitute every sequence of at least 3 whitespaces.
  # From the 238 CMIP6 table - variable combinations which are not in the CMIP7 request, 101 unique CMIP6 variables are requested in the CMIP7 request.

  # Create the combined files with the CMIP7 requested variables for all priorities with the ECE3 - CMIP6 matched identification info where possible,
  # ordered in a way to allow convenient working on these lists:
  # Depending on the genecec-cmip7 input files:
  #  cmip7-request-v1.2.2.6-all/cmip7-request-v1.2.2.6-all-alphabetic-ordered.xml
  #  ./xml-files/genecec-cmip7/request-overview-cmip6-pextra-all-ECE3-CC-neat-formatted.xml
  #  ./xml-files/genecec-cmip7/ping-files/ec-earth-ping-neat-formatted.xml
  if [ "${request_update}" = true ]; then
   echo " The option request_update has the manual activated value ${request_update}."
   # In case of a data request update: Use the line below instead:
   ./simplified-identify-ece4-cmip7-request.py ${data_request_version} -m -o ${data_request_version_manual_edit} > simplified-identify-ece4-cmip7-request.log
   # Archive the most important, best ordered XML files:
   rsync -a xml-files/genecec-cmip7/identify-ece4-cmip7/cmip7-request-${data_request_version}-all-full-identified-freq-mc-prio.xml      xml-files/
   rsync -a xml-files/genecec-cmip7/identify-ece4-cmip7/cmip7-request-${data_request_version}-all-full-unidentified-freq-realm-prio.xml xml-files/
   # Add them under git:
   git add xml-files/cmip7-request-${data_request_version}-all-full-identified-freq-mc-prio.xml
   git add xml-files/cmip7-request-${data_request_version}-all-full-unidentified-freq-realm-prio.xml
  else
   echo " The option request_update has the default value ${request_update}."
   ./simplified-identify-ece4-cmip7-request.py ${data_request_version} -m > simplified-identify-ece4-cmip7-request.log
  fi
  mv -f simplified-identify-ece4-cmip7-request.log archive/log-files/${version}/

  # Create an OIFS field_def file.
  # Depending on the genecec-cmip7 input files:
  #  ./xml-files/genecec-cmip7/ec-earth-definition/ec-earth-definition-inherited-neat-formatted.xml
  #  ./xml-files/genecec-cmip7/identify-ece4-cmip7/cmip7-request-v1.2.2.6-all-full-priority.xml
  ./generate_cmip7_oifs_field_def.py ${data_request_version} -v -m > generate_cmip7_oifs_field_def.log
  ./generate_cmip7_oifs_field_def.py ${data_request_version} -v -a > generate_cmip7_oifs_field_def.log
  ./generate_cmip7_oifs_field_def.py ${data_request_version} -v    > generate_cmip7_oifs_field_def.log
  mv -f generate_cmip7_oifs_field_def.log archive/log-files/${version}/

  # Archive the basic file for identifying the variable code names of M7 (so far denoted with place holders):
  rsync -a xml-files/genecec-cmip7/oifs-field_def/field_def_oifs_cmip7_id_m7.xml.j2 xml-files/

  # Removing from the latter produced file all the variables with a not yet valid id:
  grep -v -e 'id="None"' -e 'id="M7_no' xml-files/genecec-cmip7/oifs-field_def/field_def_oifs_cmip7.xml.j2 > xml-files/genecec-cmip7/oifs-field_def/field_def_oifs_cmip7_cleaned.xml.j2
  number_of_variables=`grep -e '<field' xml-files/genecec-cmip7/oifs-field_def/field_def_oifs_cmip7_cleaned.xml.j2 | wc -l # 382`
  echo
  echo " The xml-files/genecec-cmip7/oifs-field_def/field_def_oifs_cmip7_cleaned.xml.j2 contains ${number_of_variables} well defined variables."

 # Experiment requests are archived in the xml-files/experiment-requests/ directory. Here a kind
 # of intermediate layer is created because also CMIP7 adjusted data requests could be made. For
 # instance combined requests, or manual adjusted requests.
 # We choose the *-priority-ordered.xml because these files already include all the data request
 # attributes (and thus the CMOR table attributes). This means an xml merge tool has to be added
 # to combine two xml files.
 # Another choice could have been to use the json file, with the advantage that we have a json file
 # merge tool already.
 mkdir -p xml-files/experiment-requests/
 ./cmip7-request.py -a -e historical    -p core ${data_request_version} > cmip7-request-${data_request_version}-core-historical.log
 ./cmip7-request.py -a -e piControl     -p high ${data_request_version} > cmip7-request-${data_request_version}-high-piControl.log
 ./cmip7-request.py -a -e historical    -p high ${data_request_version} > cmip7-request-${data_request_version}-high-historical.log
 ./cmip7-request.py -a -e esm-hist      -p high ${data_request_version} > cmip7-request-${data_request_version}-high-esm-hist.log
 ./cmip7-request.py -a -e esm-piControl -p high ${data_request_version} > cmip7-request-${data_request_version}-high-esm-piControl.log
 mv -f cmip7-request-${data_request_version}-core-historical.log        cmip7-request-${data_request_version}-historical/
 mv -f cmip7-request-${data_request_version}-high-piControl.log         cmip7-request-${data_request_version}-piControl/
 mv -f cmip7-request-${data_request_version}-high-historical.log        cmip7-request-${data_request_version}-historical/
 mv -f cmip7-request-${data_request_version}-high-esm-hist.log          cmip7-request-${data_request_version}-esm-hist/
 mv -f cmip7-request-${data_request_version}-high-esm-piControl.log     cmip7-request-${data_request_version}-esm-piControl/
 rsync -a cmip7-request-${data_request_version}-historical/cmip7-request-${data_request_version}-historical-priority-ordered.xml       xml-files/experiment-requests/cmip7-request-${data_request_version}-core.xml
 rsync -a cmip7-request-${data_request_version}-piControl/cmip7-request-${data_request_version}-piControl-priority-ordered.xml         xml-files/experiment-requests/
 rsync -a cmip7-request-${data_request_version}-historical/cmip7-request-${data_request_version}-historical-priority-ordered.xml       xml-files/experiment-requests/
 rsync -a cmip7-request-${data_request_version}-esm-piControl/cmip7-request-${data_request_version}-esm-piControl-priority-ordered.xml xml-files/experiment-requests/
 rsync -a cmip7-request-${data_request_version}-esm-hist/cmip7-request-${data_request_version}-esm-hist-priority-ordered.xml           xml-files/experiment-requests/


  # Creating NEMO & OIFS file_def files and the .ins LPJG file:
  ./genecec-cmip7-file_def-files.py config-genecec-cmip7-file_def > genecec-cmip7-file_def-files.log


 ## With that we can run (actually this script is REPLACED BY the            identify-ece4-cmip7-request.py script):
  # With that we can run (actually this script is REPLACED BY the simplified-identify-ece4-cmip7-request.py script):
  # Depending on the genecec-cmip7 input files:
  #  cmip7-request-v1.2.2.6-all/cmip7-request-v1.2.2.6-all-frequency-ordered.xml
  #  ./xml-files/genecec-cmip7/request-overview-cmip6-pextra-all-ECE3-CC-neat-formatted.xml
 #./cmip7-variable-identification-with-help-of-ECE3-CMIP6.py > cmip7-variable-identification-with-help-of-ECE3-CMIP6.log


  # Archive the results from the cmip7-request.py call which creates the cmip7-request-v1.2.2.6-all:
  rsync -a --mkpath cmip7-request-${data_request_version}-all/ archive/cmip7-request-${data_request_version}-all/${version}

 ## Create a backup reference of all            identify-ece4-cmip7-request.py created files:
  # Create a backup reference of all simplified-identify-ece4-cmip7-request.py created files:
  rsync -a --mkpath xml-files/genecec-cmip7/ archive/genecec-cmip7/${version}


  # Check:
 #diff -r cmip7-request-${data_request_version}-all/ archive/cmip7-request-${data_request_version}-all/${version}
 #diff -r xml-files/genecec-cmip7/                   archive/genecec-cmip7/${version}

else
  echo
  echo " This scripts requires one argument:"
  echo "  - Argument 1: version of created directories"
  echo " For instance:"
  echo "  $0 v01 &> ${0/.sh/.log}-v01"
  echo " When finished the log file can be moved like:"
  echo "  mv -f ${0/.sh/.log}-v01 archive/log-files/v01/"
  echo
fi
