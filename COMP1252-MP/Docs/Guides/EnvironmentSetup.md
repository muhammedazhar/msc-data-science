# Environment Setup for the COMP1252-MP Project

## 1. Install Anaconda

Download the latest version of Anaconda from [here](https://www.anaconda.com/products/individual). You also other anaconda distributions like Miniconda.

## 2. Create a new environment

To create a new environment, run the following commands:

```bash
conda create --name COMP1252-MP python=3.10
conda activate COMP1252-MP
```

## 3. Install the required packages

From the `COMP1252-MP` directory, use the activated environment's Python:

```bash
python -m pip install -r Docs/requirements.txt
python -m pip check
python - <<'PY'
import rasterio
with rasterio.Env() as env:
    assert 'JP2OpenJPEG' in env.drivers(), 'Missing Sentinel-2 JPEG 2000 driver'
    print('Rasterio', rasterio.__version__, 'GDAL', rasterio.__gdal_version__)
PY
```

The project uses the GDAL runtime bundled with the Rasterio wheel. Installing
the separate GDAL Python bindings can trigger a source build that requires
`gdal-config`. The pinned numerical and geospatial versions preserve the
saved pixel quality policy.

## 4. Register the Jupyter kernel for notebook use

To install the required Jupyter GPU Kernel, run the following command:

```bash
python -m ipykernel install --user --name=COMP1252-MP --display-name "COMP1252-MP"
```

The confirm the installation of the Jupyter Kernel, check the available kernels in the Jupyter Notebook kernel selection menu or by running the following command:

```bash
jupyter kernelspec list
```

Alternatively, you can also run the [`kernel_check.py`](../../Solutions/kernel_check.py) script to check the installation of the Jupyter Kernel.
Look at the top-right corner of the notebook interface. The name of the currently selected kernel is displayed there.

## macOS cloud QA runtime

LightGBM needs the OpenMP runtime for the frozen cloud classifier. If
the loader reports missing `libomp.dylib`, run `brew install libomp`
from the project directory. A passing unit suite alone does not exercise
this native import. Check it in the project environment with
`OMP_NUM_THREADS=1 python -c "from s2cloudless import S2PixelCloudDetector"`.
