"""4.3: QGIS に読み込んだ集計結果を as_geopandas() で GeoDataFrame にし、CSV に書き出す。

比較は cross_check.py が行う。使い方: bash scripts/qgis_python.sh scripts/qgis_as_geopandas.py IN.parquet OUT.csv
"""

import os
import sys

from qgis.core import Qgis, QgsApplication, QgsVectorLayer

QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
app = QgsApplication([], False)
app.initQgis()
layer = QgsVectorLayer(sys.argv[1], "ndvi", "ogr")
assert layer.isValid()
gdf = layer.as_geopandas()
gdf["area_m2"] = gdf.area
print(Qgis.QGIS_VERSION, type(gdf), gdf.crs, gdf.geom_type.unique(), gdf.dtypes.to_dict())
gdf.drop(columns="geometry").to_csv(sys.argv[2], index=False, float_format="%.17g")
sys.stdout.flush()
os._exit(0)
