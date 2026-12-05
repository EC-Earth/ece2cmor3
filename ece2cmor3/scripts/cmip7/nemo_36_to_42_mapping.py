# Format:
# "old_nemo36_id": ("new_nemo42_id", new_expr, new_grid_ref)
#   - new_expr: None = keep existing expression; "" = clear expression; str = replace expression
#   - new_grid_ref: None = keep existing grid_ref; "" = remove grid_ref (inherit from field_def); str = set grid_ref

NEMO36_TO_42_v1 = {
    # --- Sea ice (LIM3 -> SI3, field_def_nemo-ice.xml.j2) ---
    "uice_mv":                 ("uice_cmip"           , None, None              ),
    "vice_mv":                 ("vice_cmip"           , None, None              ),
    "icevel_mv":               ("icevel_cmip"         , None, None              ),
    "icesmass":                ("icemass_cmip"        , None, None              ),
    "snomass":                 ("snwmass_cmip"        , None, None              ),
    "snothic":                 ("snwthic_cmip"        , None, None              ),
    "icestK":                  ("icettop_cmip"        , ""  , None              ), # Already in Kelvin in field_def
    "icesntK":                 ("icetsni_cmip"        , ""  , None              ), # Already in Kelvin in field_def
    "icehcneg":                ("icehc_cmip"          , None, None              ),
    "isnhcneg":                ("snwhc_cmip"          , None, None              ),
    "hfxconbo":                ("hfxcndbot_cmip"      , None, None              ),
    "hfxconsu":                ("hfxcndtop_cmip"      , None, None              ),
    "iceconc_cat_pct_mv":      ("iceconc_cat_pct_cmip", None, None              ),
    "icethic_cat_mv":          ("icethic_cat_cmip"    , None, None              ),
    "snowthic_cat_mv":         ("snwthic_cat_cmip"    , None, None              ),
    # --- Sea-ice scalars (inherit grid from field_def; avoid grid_time) ---
    "NH_sc_icearea":           ("NH_icearea"          , None, ""                ),
    "SH_sc_icearea":           ("SH_icearea"          , None, ""                ),
    "NH_sc_iceextt":           ("NH_iceextt"          , None, ""                ),
    "SH_sc_iceextt":           ("SH_iceextt"          , None, ""                ),
    "NH_sc_icevolu":           ("NH_icevolu"          , None, ""                ),
    "SH_sc_icevolu":           ("SH_icevolu"          , None, ""                ),
    # --- Ocean 2D / 3D (field_def_nemo-oce.xml.j2) ---
    "sbs_e3tb":                ("sbs"                 , ""   , "grid_T_2D_inner"), # Already bottom salinity
    "toce_potb_e3tb":          ("sbt"                 , ""   , "grid_T_2D_inner"), # Already bottom temp
    "bn2_e3t":                 ("bn2"                 , "bn2", "grid_W_3D"      ), # Use "bn2 * e3t" if thickness-weighted is needed
    "sst_pot2":                ("sst2"                , ""   , None             ), # Already sst * sst in field_def
    "mldr10_3max":             ("mldr10_3"            , None , None             ), # Ensure operation="maximum" on tag
    "mldr10_3min":             ("mldr10_3"            , None , None             ), # Ensure operation="minimum" on tag
    "toce_pot_vmean300":       ("toce_vmean300"       , ""   , "grid_T_vsum"    ),
    "uoce_e3u_vsum_e2u_cumul": ("uocetr_vsum_cumul"   , None , None             ),
    # --- Ocean global scalars (grid_scalar replaces grid_time) ---
    "scmastot":                ("masstot"             , None , "grid_scalar"    ),
    "scvoltot":                ("voltot"              , None , "grid_scalar"    ),
    "sctemtot":                ("temptot"             , None , "grid_scalar"    ),
    "scsaltot":                ("saltot"              , None , "grid_scalar"    ),
    "scsshtst":                ("sshthster"           , None , "grid_scalar"    ),
    "scssstot":                ("sshsteric"           , None , "grid_scalar"    ),
    "scssttot":                ("ssttot"              , None , "grid_scalar"    ),
    "sctemtotpot":             ("temptot_pot"         , None , "grid_scalar"    ),
}


import re


def map_and_adjust_nemo_36_to_42_legacy(field_elem):
  fref = field_elem.attrib.get("field_ref")
  if fref in NEMO36_TO_42_v4:
    new_fref, new_expr, new_grid = NEMO36_TO_42_v4[fref]
    field_elem.set("field_ref", new_fref)

    if new_expr is not None:
      field_elem.text = new_expr

    if new_grid is not None:
      if new_grid == "":
        field_elem.attrib.pop("grid_ref", None)
      else:
        field_elem.set("grid_ref", new_grid)

    if fref.endswith("max"):
      field_elem.set("operation", "maximum")
    elif fref.endswith("min"):
      field_elem.set("operation", "minimum")

  # Translate any remaining legacy NEMO 3.6 tokens inside inline expressions
  # (e.g. @NCHL_E3T -> @NCHL_e3t, @GOC_E3T -> @GOC_e3t, sopht_vt_3bsn -> sophtvtr, $rau0 -> $rho0)
  if field_elem.text and field_elem.text.strip():
    field_elem.text = re.sub(
        r"\b[a-zA-Z_][a-zA-Z0-9_]*\b",
        lambda m: (
            NEMO36_TO_42_v4[m.group(0)][0]
            if m.group(0) in NEMO36_TO_42_v4
            else m.group(0)
        ),
        field_elem.text,
    )
    field_elem.text = field_elem.text.replace("rau0", "rho0")

  return field_elem


########################################################################




 # Watch out for expressions like "sbs_e3tb / e3tb" or "toce_potb_e3tb / e3tb":
 # Once sbs_e3tb -> sbs and toce_potb_e3tb -> sbt, they are already divided by thickness!

########################################################################


 #  Important note on sbs_e3tb and toce_potb_e3tb: In your old NEMO 3.6 ping file, those two almost certainly had an inline expression like sbs_e3tb / e3tb and toce_potb_e3tb / e3tb. Since NEMO 4.2's sbs and sbt are already bottom salinity and temperature (not thickness-weighted), clear .text = "" when replacing sbs_e3tb → sbs and toce_potb_e3tb → sbt!
 #  Important note on NH_ice* / SH_ice*: Check whether those lines in your file_def had grid_ref="grid_time" (from our earlier check). In field_def_nemo-ice.xml.j2, NH_icearea, SH_icearea, etc. already inherit their scalar grid—so omit grid_ref (or use grid_scalar) on those scalar lines rather than grid_time.


 # 4 Quick Rules When Applying NEMO36_TO_42 in Your Script

 # 1. sbs_e3tb and toce_potb_e3tb: Clear the inline division expression (.text = ""), because sbs and sbt are already divided by thickness.
 # 2. bn2_e3t: Replace bn2_e3t with bn2 * e3t (or if your CMIP variable is obvfsq in s-2, simply field_ref="bn2" with .text = "").
 # 3. mldr10_3max / mldr10_3min: Set operation="maximum" / operation="minimum" on the <field> tag when replacing with mldr10_3.
 # 4. Global scalars (masstot, voltot, temptot, etc.) and NH_ice* / SH_ice*: Ensure they don't carry grid_ref="grid_time" (use grid_ref="grid_scalar" or omit grid_ref so they inherit it from field_def).
 # 5. Keep your is_field_supported filter at the end so any leftover items without direct equivalents (toce_pot_vmean, toce_pot_vmean700, toce_pot_vmean2000, convSpsu, rau0) are safely skipped without breaking the run.
 # If you apply this NEMO36_TO_42 dictionary in your generator script and run your test, let me know if all recovered CMIP7 ocean/sea-ice variables write cleanly or if any single variable needs a tweak.



########################################################################






# Format:
# "old_nemo36_id": ("new_nemo42_id", new_expr, new_grid_ref)
#   - new_expr: None = keep existing expression; "" = clear expression; str = replace expression
#   - new_grid_ref: None = keep existing grid_ref; "" = remove grid_ref (inherit from field_def); str = set grid_ref



legacy_basin_diagnostics_map = {
  # 1. Total Transports (Note the structural name change to vtr)
  "sopht_vt_3bsn":  {"field_ref": "sophtvtr",  "grid_ref": "znl_T_2D"}, # Total Heat Transport
  "sopst_vs_3bsn":  {"field_ref": "sopstvtr",  "grid_ref": "znl_T_2D"}, # Alternative total salt transport name
  "sopst_vt_3bsn":  {"field_ref": "sopstvtr",  "grid_ref": "znl_T_2D"}, # Standard total Salt Transport
  # 2. Overturning Components (Stripped _3bsn)
  "sophtove_3bsn":  {"field_ref": "sophtove",  "grid_ref": "znl_T_2D"}, # Overturning Heat Transport
  "sopstove_3bsn":  {"field_ref": "sopstove",  "grid_ref": "znl_T_2D"}, # Overturning Salt Transport
  # 3. Gyre Components (Stripped _3bsn)
  "sophtgyre_3bsn": {"field_ref": "sophtgyre", "grid_ref": "znl_T_2D"}, # Gyre Heat Transport
  "sopstgyre_3bsn": {"field_ref": "sopstgyre", "grid_ref": "znl_T_2D"}, # Gyre Salt Transport
  # 4. Barotropic Components (Stripped _3bsn)
  "sophtbtr_3bsn":  {"field_ref": "sophtbtr",  "grid_ref": "znl_T_2D"}, # Barotropic Heat Transport
  "sopstbtr_3bsn":  {"field_ref": "sopstbtr",  "grid_ref": "znl_T_2D"}, # Barotropic Salt Transport
  # 5. Mesoscale Eddy Advection Fluxes (Stripped _3bsn)
  "sophteiv_3bsn":  {"field_ref": "sophteiv",  "grid_ref": "znl_T_2D"}, # Eddy Induced Heat Transport
  "sopsteiv_3bsn":  {"field_ref": "sopsteiv",  "grid_ref": "znl_T_2D"}, # Eddy Induced Salt Transport
  # 6. Lateral Diffusion / Mixing Components (Stripped _3bsn)
  "sophtldf_3bsn":  {"field_ref": "sophtldf",  "grid_ref": "znl_T_2D"}, # Lateral Diffusive Heat Transport
  "sopstldf_3bsn":  {"field_ref": "sopstldf",  "grid_ref": "znl_T_2D"}, # Lateral Diffusive Salt Transport
  # 7. Core Zonal Structural Variables (Note the W-staggering shift on overturning streamfunction)
  "zomsf_3bsn"   :  {"field_ref": "zomsf",     "grid_ref": "znl_W_3D"}, # Overturning Stream-Function
  "mld_3bsn"     :  {"field_ref": "zotem",     "grid_ref": "znl_T_3D"}, # Zonal Mean Temperature profile
}








# Format:
# "old_nemo36_id": ("new_nemo42_id", new_expr, new_grid_ref)
#   - new_expr: None = keep existing expression; "" = clear expression; str = replace expression
#   - new_grid_ref: None = keep existing grid_ref; "" = remove grid_ref (inherit from field_def); str = set grid_ref

NEMO36_TO_42_v2 = {
    # --- Sea ice (LIM3 -> SI3, field_def_nemo-ice.xml.j2) ---
    "uice_mv": ("uice_cmip", None, None),
    "vice_mv": ("vice_cmip", None, None),
    "icevel_mv": ("icevel_cmip", None, None),
    "icesmass": ("icemass_cmip", None, None),
    "snomass": ("snwmass_cmip", None, None),
    "snothic": ("snwthic_cmip", None, None),
    "icestK": ("icettop_cmip", "", None),  # Already in Kelvin in field_def
    "icesntK": ("icetsni_cmip", "", None),  # Already in Kelvin in field_def
    "icehcneg": ("icehc_cmip", None, None),
    "isnhcneg": ("snwhc_cmip", None, None),
    "hfxconbo": ("hfxcndbot_cmip", None, None),
    "hfxconsu": ("hfxcndtop_cmip", None, None),
    "iceconc_cat_pct_mv": ("iceconc_cat_pct_cmip", None, None),
    "icethic_cat_mv": ("icethic_cat_cmip", None, None),
    "snowthic_cat_mv": ("snwthic_cat_cmip", None, None),
    # --- Sea-ice scalars (inherit grid from field_def; avoid grid_time) ---
    "NH_sc_icearea": ("NH_icearea", None, ""),
    "SH_sc_icearea": ("SH_icearea", None, ""),
    "NH_sc_iceextt": ("NH_iceextt", None, ""),
    "SH_sc_iceextt": ("SH_iceextt", None, ""),
    "NH_sc_icevolu": ("NH_icevolu", None, ""),
    "SH_sc_icevolu": ("SH_icevolu", None, ""),
    # --- Ocean 2D / 3D (field_def_nemo-oce.xml.j2) ---
    "sbs_e3tb": ("sbs", "", "grid_T_2D_inner"),  # Already bottom salinity
    "toce_potb_e3tb": ("sbt", "", "grid_T_2D_inner"),  # Already bottom temp
    "bn2_e3t": ("bn2", "", "grid_W_3D"),  # Direct bn2 (s-2); use "bn2 * e3t" if thickness-weighted needed
    "sst_pot2": ("sst2", "", None),  # Already sst * sst in field_def
    "mldr10_3max": ("mldr10_3", None, None),  # Ensure operation="maximum" on tag
    "mldr10_3min": ("mldr10_3", None, None),  # Ensure operation="minimum" on tag
    "toce_pot_vmean300": ("toce_vmean300", "", "grid_T_vsum"),
    "uoce_e3u_vsum_e2u_cumul": ("uocetr_vsum_cumul", None, None),
    # --- Ocean global scalars (grid_scalar replaces grid_time) ---
    "scmastot": ("masstot", None, "grid_scalar"),
    "scvoltot": ("voltot", None, "grid_scalar"),
    "sctemtot": ("temptot", None, "grid_scalar"),
    "scsaltot": ("saltot", None, "grid_scalar"),
    "scsshtst": ("sshthster", None, "grid_scalar"),
    "scssstot": ("sshsteric", None, "grid_scalar"),
    "scssttot": ("ssttot", None, "grid_scalar"),
    "sctemtotpot": ("temptot_pot", None, "grid_scalar"),
    # --- Legacy 3-basin zonal diagnostics (_3bsn -> NEMO 4.2 diaptr) ---
    # 1. Total Transports (renamed to vtr)
    "sopht_vt_3bsn": ("sophtvtr", None, "grid_znl_T_2D"),
    "sopst_vs_3bsn": ("sopstvtr", None, "grid_znl_T_2D"),
    "sopst_vt_3bsn": ("sopstvtr", None, "grid_znl_T_2D"),
    # 2. Overturning Components
    "sophtove_3bsn": ("sophtove", None, "grid_znl_T_2D"),
    "sopstove_3bsn": ("sopstove", None, "grid_znl_T_2D"),
    # 3. Gyre Components
    "sophtgyre_3bsn": ("sophtgyre", None, "grid_znl_T_2D"),
    "sopstgyre_3bsn": ("sopstgyre", None, "grid_znl_T_2D"),
    # 4. Barotropic Components
    "sophtbtr_3bsn": ("sophtbtr", None, "grid_znl_T_2D"),
    "sopstbtr_3bsn": ("sopstbtr", None, "grid_znl_T_2D"),
    # 5. Mesoscale Eddy Advection Fluxes
    "sophteiv_3bsn": ("sophteiv", None, "grid_znl_T_2D"),
    "sopsteiv_3bsn": ("sopsteiv", None, "grid_znl_T_2D"),
    # 6. Lateral Diffusion / Mixing Components
    "sophtldf_3bsn": ("sophtldf", None, "grid_znl_T_2D"),
    "sopstldf_3bsn": ("sopstldf", None, "grid_znl_T_2D"),
    # 7. Core Zonal Structural Variables
    "zomsf_3bsn": ("zomsf", None, "grid_znl_W_3D"),
    "mld_3bsn": ("zotem", None, "grid_znl_T_3D"),
}
















NEMO36_TO_42_v3 = {
    # --- Sea ice (LIM3 -> SI3, field_def_nemo-ice.xml.j2) ---
    "uice_mv": ("uice_cmip", None, None),
    "vice_mv": ("vice_cmip", None, None),
    "icevel_mv": ("icevel_cmip", None, None),
    "icesmass": ("icemass_cmip", None, None),
    "snomass": ("snwmass_cmip", None, None),
    "snothic": ("snwthic_cmip", None, None),
    "icestK": ("icettop_cmip", "", None),  # Already in Kelvin in field_def
    "icesntK": ("icetsni_cmip", "", None),  # Already in Kelvin in field_def
    "icehcneg": ("icehc_cmip", None, None),
    "isnhcneg": ("snwhc_cmip", None, None),
    "hfxconbo": ("hfxcndbot_cmip", None, None),
    "hfxconsu": ("hfxcndtop_cmip", None, None),
    "iceconc_cat_pct_mv": ("iceconc_cat_pct_cmip", None, None),
    "icethic_cat_mv": ("icethic_cat_cmip", None, None),
    "snowthic_cat_mv": ("snwthic_cat_cmip", None, None),
    # --- Sea-ice scalars (inherit grid from field_def; avoid grid_time) ---
    "NH_sc_icearea": ("NH_icearea", None, ""),
    "SH_sc_icearea": ("SH_icearea", None, ""),
    "NH_sc_iceextt": ("NH_iceextt", None, ""),
    "SH_sc_iceextt": ("SH_iceextt", None, ""),
    "NH_sc_icevolu": ("NH_icevolu", None, ""),
    "SH_sc_icevolu": ("SH_icevolu", None, ""),
    # --- Ocean 2D / 3D (field_def_nemo-oce.xml.j2) ---
    "sbs_e3tb": ("sbs", "", "grid_T_2D_inner"),
    "toce_potb_e3tb": ("sbt", "", "grid_T_2D_inner"),
    "bn2_e3t": ("bn2", "", "grid_W_3D"),
    "sst_pot2": ("sst2", "", None),
    "mldr10_3max": ("mldr10_3", None, None),
    "mldr10_3min": ("mldr10_3", None, None),
    "toce_pot_vmean300": ("toce_vmean300", "", "grid_T_vsum"),
    "uoce_e3u_vsum_e2u_cumul": ("uocetr_vsum_cumul", None, None),
    # --- Ocean global scalars (grid_scalar replaces grid_time) ---
    "scmastot": ("masstot", None, "grid_scalar"),
    "scvoltot": ("voltot", None, "grid_scalar"),
    "sctemtot": ("temptot", None, "grid_scalar"),
    "scsaltot": ("saltot", None, "grid_scalar"),
    "scsshtst": ("sshthster", None, "grid_scalar"),
    "scssstot": ("sshsteric", None, "grid_scalar"),
    "scssttot": ("ssttot", None, "grid_scalar"),
    "sctemtotpot": ("temptot_pot", None, "grid_scalar"),
    # --- Legacy 3-basin zonal diagnostics (_3bsn -> NEMO 4.2 diaptr) ---
    # 1. Total Transports
    "sopht_vt_3bsn": ("sophtvtr", None, "grid_znl_T_2D"),
    "sopst_vs_3bsn": ("sopstvtr", None, "grid_znl_T_2D"),
    "sopst_vt_3bsn": ("sopstvtr", None, "grid_znl_T_2D"),
    # 2. Overturning Components
    "sophtove_3bsn": ("sophtove", None, "grid_znl_T_2D"),
    "sopstove_3bsn": ("sopstove", None, "grid_znl_T_2D"),
    # 3. Gyre Components (derived directly in NEMO 4.2 from vtr - ove - btr)
    "sophtgyre_3bsn": (
        "sophtvtr",
        "sophtvtr - sophtove - sophtbtr",
        "grid_znl_T_2D",
    ),
    "sopstgyre_3bsn": (
        "sopstvtr",
        "sopstvtr - sopstove - sopstbtr",
        "grid_znl_T_2D",
    ),
    # 4. Barotropic Components
    "sophtbtr_3bsn": ("sophtbtr", None, "grid_znl_T_2D"),
    "sopstbtr_3bsn": ("sopstbtr", None, "grid_znl_T_2D"),
    # 5. Mesoscale Eddy Advection Fluxes
    "sophteiv_3bsn": ("sophteiv", None, "grid_znl_T_2D"),
    "sopsteiv_3bsn": ("sopsteiv", None, "grid_znl_T_2D"),
    # 6. Lateral Diffusion / Mixing Components
    "sophtldf_3bsn": ("sophtldf", None, "grid_znl_T_2D"),
    "sopstldf_3bsn": ("sopstldf", None, "grid_znl_T_2D"),
    # 7. Core Zonal Structural Variables
    "zomsf_3bsn": ("zomsf", None, "grid_znl_W_3D"),
    "mld_3bsn": ("zotem", None, "grid_znl_T_3D"),
}

NEMO36_TO_42_v4 = {
    # --- Sea ice (LIM3 -> SI3, field_def_nemo-ice.xml.j2) ---
    "uice_mv":                 ("uice_cmip"           , None                            , None             ),
    "vice_mv":                 ("vice_cmip"           , None                            , None             ),
    "icevel_mv":               ("icevel_cmip"         , None                            , None             ),
    "icesmass":                ("icemass_cmip"        , None                            , None             ),
    "snomass":                 ("snwmass_cmip"        , None                            , None             ),
    "snothic":                 ("snwthic_cmip"        , None                            , None             ),
    "icestK":                  ("icettop_cmip"        , ""                              , None             ), # Already in Kelvin in field_def
    "icesntK":                 ("icetsni_cmip"        , ""                              , None             ), # Already in Kelvin in field_def
    "icehcneg":                ("icehc_cmip"          , None                            , None             ),
    "isnhcneg":                ("snwhc_cmip"          , None                            , None             ),
    "hfxconbo":                ("hfxcndbot_cmip"      , None                            , None             ),
    "hfxconsu":                ("hfxcndtop_cmip"      , None                            , None             ),
    "iceconc_cat_pct_mv":      ("iceconc_cat_pct_cmip", None                            , None             ),
    "icethic_cat_mv":          ("icethic_cat_cmip"    , None                            , None             ),
    "snowthic_cat_mv":         ("snwthic_cat_cmip"    , None                            , None             ),
    # --- Sea-ice scalars (inherit grid from field_def; avoid grid_time) ---
    "NH_sc_icearea":           ("NH_icearea"          , None                            , ""               ),
    "SH_sc_icearea":           ("SH_icearea"          , None                            , ""               ),
    "NH_sc_iceextt":           ("NH_iceextt"          , None                            , ""               ),
    "SH_sc_iceextt":           ("SH_iceextt"          , None                            , ""               ),
    "NH_sc_icevolu":           ("NH_icevolu"          , None                            , ""               ),
    "SH_sc_icevolu":           ("SH_icevolu"          , None                            , ""               ),
    # --- Ocean 2D / 3D (field_def_nemo-oce.xml.j2) ---
    "sbs_e3tb":                ("sbs"                 , ""                              , "grid_T_2D_inner"), # Already bottom salinity
    "toce_potb_e3tb":          ("sbt"                 , ""                              , "grid_T_2D_inner"), # Already bottom temp
    "bn2_e3t":                 ("bn2"                 , ""                              , "grid_W_3D"      ), # Direct bn2 (s-2); use "bn2 * e3t" if thickness-weighted needed
    "sst_pot2":                ("sst2"                , ""                              , None             ), # Already sst * sst in field_def
    "mldr10_3max":             ("mldr10_3"            , None                            , None             ), # Ensure operation="maximum" on tag
    "mldr10_3min":             ("mldr10_3"            , None                            , None             ), # Ensure operation="minimum" on tag
    "toce_pot_vmean300":       ("toce_vmean300"       , ""                              , "grid_T_vsum"    ),
    "uoce_e3u_vsum_e2u_cumul": ("uocetr_vsum_cumul"   , None                            , None             ),
    # --- Ocean global scalars (grid_scalar replaces grid_time) ---
    "scmastot":                ("masstot"             , None                            , "grid_scalar"    ),
    "scvoltot":                ("voltot"              , None                            , "grid_scalar"    ),
    "sctemtot":                ("temptot"             , None                            , "grid_scalar"    ),
    "scsaltot":                ("saltot"              , None                            , "grid_scalar"    ),
    "scsshtst":                ("sshthster"           , None                            , "grid_scalar"    ),
    "scssstot":                ("sshsteric"           , None                            , "grid_scalar"    ),
    "scssttot":                ("ssttot"              , None                            , "grid_scalar"    ),
    "sctemtotpot":             ("temptot_pot"         , None                            , "grid_scalar"    ),
    # --- Legacy 3-basin zonal diagnostics (_3bsn -> NEMO 4.2 diaptr) ---
    # 1. Total Transports (renamed to vtr)
    "sopht_vt_3bsn":           ("sophtvtr"            , None                            , "grid_znl_T_2D"  ),
    "sopst_vs_3bsn":           ("sopstvtr"            , None                            , "grid_znl_T_2D"  ),
    "sopst_vt_3bsn":           ("sopstvtr"            , None                            , "grid_znl_T_2D"  ),
    # 2. Overturning Components
    "sophtove_3bsn":           ("sophtove"            , None                            , "grid_znl_T_2D"  ),
    "sopstove_3bsn":           ("sopstove"            , None                            , "grid_znl_T_2D"  ),
    # 3. Gyre Components (derived directly in NEMO 4.2 from vtr - ove - btr)
    "sophtgyre_3bsn":          ("sophtvtr"            , "sophtvtr - sophtove - sophtbtr", "grid_znl_T_2D"  ),
    "sopstgyre_3bsn":          ("sopstvtr"            , "sopstvtr - sopstove - sopstbtr", "grid_znl_T_2D"  ),
    # 4. Barotropic Components
    "sophtbtr_3bsn":           ("sophtbtr"            , None                            , "grid_znl_T_2D"  ),
    "sopstbtr_3bsn":           ("sopstbtr"            , None                            , "grid_znl_T_2D"  ),
    # 5. Mesoscale Eddy Advection Fluxes
    "sophteiv_3bsn":           ("sophteiv"            , None                            , "grid_znl_T_2D"  ),
    "sopsteiv_3bsn":           ("sopsteiv"            , None                            , "grid_znl_T_2D"  ),
    # 6. Lateral Diffusion / Mixing Components
    "sophtldf_3bsn":           ("sophtldf"            , None                            , "grid_znl_T_2D"  ),
    "sopstldf_3bsn":           ("sopstldf"            , None                            , "grid_znl_T_2D"  ),
    # 7. Core Zonal Structural Variables
    "zomsf_3bsn":              ("zomsf"               , None                            , "grid_znl_W_3D"  ),
    "mld_3bsn":                ("zotem"               , None                            , "grid_znl_T_3D"  ),
    # 8. Vertical Depth-Averaged Conservative Temperature (Full depth, 0-300m, 0-700m, 0-2000m)
    "toce_pot_vmean":          ("toce_vmean"          , ""                              , "grid_T_vsum"    ),
    "toce_pot_vmean300":       ("toce_vmean300"       , ""                              , "grid_T_vsum"    ),
    "toce_pot_vmean700":       ("toce_vmean700"       , ""                              , "grid_T_vsum"    ),
    "toce_pot_vmean2000":      ("toce_vmean2000"      , ""                              , "grid_T_vsum"    ),
    # --- PISCES Biogeochemistry (NEMO 3.6 -> NEMO 4.2, field_def_nemo-pisces.xml.j2) ---
    # 1. 3D Thickness-Weighted Tracers (*_E3T -> *_e3t)
    "Alkalini_E3T":            ("Alkalini_e3t"        , None                            , None             ),
    "DCHL_E3T":                ("DCHL_e3t"            , None                            , None             ),
    "DIC_E3T":                 ("DIC_e3t"             , None                            , None             ),
    "DOC_E3T":                 ("DOC_e3t"             , None                            , None             ),
    "Fer_E3T":                 ("Fer_e3t"             , None                            , None             ),
    "NCHL_E3T":                ("NCHL_e3t"            , None                            , None             ),
    "NH4_E3T":                 ("NH4_e3t"             , None                            , None             ),
    "O2_E3T":                  ("O2_e3t"              , None                            , None             ),
    "PHY2_E3T":                ("PHY2_e3t"            , None                            , None             ),
    "PHY_E3T":                 ("PHY_e3t"             , None                            , None             ),
    "PO4_E3T":                 ("PO4_e3t"             , None                            , None             ),
    "POC_E3T":                 ("POC_e3t"             , None                            , None             ),
    "Si_E3T":                  ("Si_e3t"              , None                            , None             ),
    "ZOO2_E3T":                ("ZOO2_e3t"            , None                            , None             ),
    "ZOO_E3T":                 ("ZOO_e3t"             , None                            , None             ),
    # 2. Surface Tracers & Fluxes (*SFC_E3T / *SFC -> base field on grid_T_SFC)
    "CaCO3SFC_E3T":            ("CaCO3"               , ""                              , "grid_T_SFC"     ),
    "DCHLSFC_E3T":             ("DCHL"                , ""                              , "grid_T_SFC"     ),
    "DICSFC_E3T":              ("DIC"                 , ""                              , "grid_T_SFC"     ),
    "FerSFC_E3T":              ("Fer"                 , ""                              , "grid_T_SFC"     ),
    "NCHLSFC_E3T":             ("NCHL"                , ""                              , "grid_T_SFC"     ),
    "NH4SFC_E3T":              ("NH4"                 , ""                              , "grid_T_SFC"     ),
    "NO3SFC_E3T":              ("NO3"                 , ""                              , "grid_T_SFC"     ),
    "PHSFC":                   ("PH"                  , ""                              , "grid_T_SFC"     ),
    "PHY2SFC_E3T":             ("PHY2"                , ""                              , "grid_T_SFC"     ),
    "PHYSFC_E3T":              ("PHY"                 , ""                              , "grid_T_SFC"     ),
    "TPPSFC":                  ("TPP"                 , ""                              , "grid_T_SFC"     ),
    "ZOO2SFC_E3T":             ("ZOO2"                , ""                              , "grid_T_SFC"     ),
    "ZOOSFC_E3T":              ("ZOO"                 , ""                              , "grid_T_SFC"     ),
    # 3. Vertically Integrated Primary Production
    "INTPPPHY":                ("INTPPPHYN"           , None                            , "grid_T_vsum"    ),
    "INTPPPHY2":               ("INTPPPHYD"           , None                            , "grid_T_vsum"    ),
    "GOC_E3T":                 ("GOC_e3t"             , None                            , None             ),
}
