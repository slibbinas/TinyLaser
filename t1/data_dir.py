# The T1 filesystem image is built from t1/data instead of FluidNC/data.
Import("env")

env.Replace(PROJECT_DATA_DIR=env.subst("$PROJECT_DIR/t1/data"))
