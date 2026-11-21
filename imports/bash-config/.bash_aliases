# Project paths
DIR_CODE="$HOME/code"
DIR_PY="$DIR_CODE/py"
DIR_PROJECTS="$DIR_PY/projects"
DIR_MDF="$DIR_PROJECTS/mdf"
DIR_FEATURES="$DIR_MDF/mdf/features"
DIR_MODELS="$DIR_MDF/mdf/models"
DIR_VG="$DIR_MODELS/mls_flip_level_val_gain"
DIR_DOM="$DIR_MODELS/dom_prediction"


# Change directory
cdir() {
  cd -- "$1"
}

ccode()     { cdir "$DIR_CODE"; }
cpy()       { cdir "$DIR_PY"; }
cprojects() { cdir "$DIR_PROJECTS"; }
cmdf()      { cdir "$DIR_MDF"; }
cfeatures() { cdir "$DIR_FEATURES"; }
cmodels()   { cdir "$DIR_MODELS"; }
cvg()       { cdir "$DIR_VG"; }
cdom()       { cdir "$DIR_DOM"; }


# Print directory paths
dcode()     { printf '%s\n' "$DIR_CODE"; }
dpy()       { printf '%s\n' "$DIR_PY"; }
dprojects() { printf '%s\n' "$DIR_PROJECTS"; }
dmdf()      { printf '%s\n' "$DIR_MDF"; }
dfeatures() { printf '%s\n' "$DIR_FEATURES"; }
dmodels()   { printf '%s\n' "$DIR_MODELS"; }
dvg()       { printf '%s\n' "$DIR_VG"; }
ddom()       { printf '%s\n' "$DIR_DOM"; }