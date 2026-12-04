# Workspace navigation and reset safety

The interface retains the original sidebar, scientific method names, spacing, help dialog and theme. No additional About entry or media context row is introduced.

The existing top toolbar contains Import Media, Original, Edge Detection, the original separator, Analyzed, Results and Reset. Original and Analyzed keep their independent media contexts. Edge Detection retains the original media gate and theme-defined on/off colors. Reset requires explicit confirmation, default No; internal reset calls are unchanged.

Results retains the searchable, responsive in-app dropdown, all existing scientific graph and frame panel codes, View Data Table, Export Data and Export Current Image. Only image export is available before analysis when media is loaded. Data Table and scientific results require a started analysis. The command dispatcher rechecks the workflow stage. Existing internal widget handles are preserved but not displayed for the three moved commands.

The prior sidebar and help methods are recovered from the pre-V2 backup and their integrity records restored. The original scientific source and calculations are untouched. The version and release tag remain unchanged pending visual QA and Windows/Linux validation.
