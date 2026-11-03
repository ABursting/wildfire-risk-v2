import sys, warnings
sys.path.insert(0, '/home/user/wildfire-risk-v2/src')
sys.dont_write_bytecode = True
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, xarray as xr
from wildfire.config import load_config
from wildfire import milestone2 as m2, bias, clean, features as ft
