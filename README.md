# PlotMaker

PlotMaker is a Windows desktop window for graphs and tables from ALCES zip exports. It reads Cutblock Sequencer zips and Scenario PopDyn zips. You bring the zip files. The program does not download them.

## Run

Python 3.10 or newer, with Tcl/Tk. Anaconda or Miniconda is fine.

```powershell
run_zip_reports_gui.bat

On another computer, double-click pack_zip_reports_gui.bat here, copy dist\Zip_reports_GUI.zip, unzip it, and run install_zip_reports_gui.bat. That creates .venv_zip_reports, installs numpy, matplotlib, openpyxl, and python-docx, and adds a Desktop shortcut named ALCES zip reports. Details are in INSTALL_ZIP_REPORTS.txt.

Using the window

The window has two tabs: Cutblock Sequencer, and Scenario PopDyn. Each tab lists both output groups. A run uses the group that matches each zip.

Browse opens the Windows file dialog. Select one or more zip files and they are added to the list. Open Browse again to add files from another folder. A zip already listed stays as it is, unless you pick it again, which ticks its box. Cancel leaves the list unchanged.

Clear list empties the list. Select none unticks the rows and leaves them listed. The directory box and Refresh still load every zip in a folder. Include subfolders and Show archived apply to that folder scan. A path containing old stays out of a folder scan unless Show archived is on.

Each row shows a short label, a sentence read from the filename, and the filename. Recognized zips can be ticked on either tab. Unknown bundles stay unticked.

Plot request picks figures the window already draws. A list replaces the ticks. "also" adds. "no" or "except" drops. It does not call a model.

Word report writes report.docx in that run's output folder. The document contains each plot from the run, with a numbered caption under the figure.

Wolf-density (WD) and range-disturbance (RD) PopDyn zips are written to separate folders.

Output

Results go to outputs\zip_reports\<folder>\.

Cutblock Sequencer figures cover landscape lines (habitat, carrying capacity, range disturbance, stand cost, linear features), seasonal habitat, harvest, and tables. The Harvest Sequence GeoPackage option is off until you tick it, and it reads a local Harvest_Sequence_2025.gpkg.

Scenario PopDyn figures cover population, lambda, N versus K, a caribou mortality stack for each zip, landscape lines, endpoint bars, harvest, and tables.

Scenario names

┌────────────────────────────────┬──────────────────────────────────────────────────────┐
│ Token                          │ Reading                                              │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ HS                             │ Imported harvest sequence                            │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ NoHS                           │ Scenario tool harvest at planned levels              │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ R0 / R1                        │ Cheapest eligible stand / dearest                    │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ C / S / M                      │ Caribou-only / split / moose-only stand-cost weights │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ WD / RD                        │ Wolf-density / range-disturbance pathway             │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ 70                             │ Mill-conifer 70%                                     │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ NoDCHS                         │ Dynamic Caribou Habitat Schedule off                 │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ 50pct, Area50                  │ Half of planned harvest                              │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ 75PCTSalvage                   │ 75% wildfire salvage                                 │
├────────────────────────────────┼──────────────────────────────────────────────────────┤
│ decreaseMoose / decreaseWolves │ Increased moose hunting or wolf removal              │        
