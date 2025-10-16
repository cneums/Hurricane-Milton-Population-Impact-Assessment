#!/usr/bin/env python
# coding: utf-8

# # Introduction: 
# Severe winds from tropical storms and hurricanes present a major threat to communities across the state of Florida. This project integrates county-level maximum sustained wind speeds from Hurricane Milton and population statistics to assess the spatial distribution of exposure to severe winds and quantify the risk. The goal of this project is to identify which counties face the greatest potential impact from storms similar to Hurricane Milton, thereby supporting informed decision-making by emergency management and urban planning entities. 

# # Section 0: Importing neccessary packages

# In[1]:


#import necessary packages
import pandas as pd
import folium
import json
import geopandas as gpd
import xarray as xr
import rasterio 
import numpy as np
from shapely.geometry import Point
from folium.features import GeoJsonTooltip


# # Section 1: Population By Florida County Analysis

# In[3]:


# Load population data
data_path = "co-est2024-pop-12.csv"
state_data = pd.read_csv(data_path, skiprows=1, usecols=['Geographic Area','2024'])

# Drop rows with missing population values
pop_data = state_data.dropna(subset=["2024"]).copy()
#drop the row of FLorida total population (not needed statistic)
pop_data = pop_data[pop_data["Geographic Area"] != "Florida"]

# Clean numeric column
pop_data["2024"] = (
    pop_data["2024"]
    .astype(str)
    .str.replace(",", "", regex=False)
    .astype(int)
)

# Make clean county names
pop_data["COUNTY"] = (
    pop_data["Geographic Area"]
    .str.replace(", Florida", "", regex=False)
    .str.replace(" County", "", regex=False)
    .str.replace(".","", regex=False)
)

# Load County Geometry Data
geo_path = "Florida_County_Polygons (1).geojson"

florida_geo = gpd.read_file(geo_path)

florida_geo['COUNTY']=(florida_geo['COUNTY'].str.replace(".","",regex=False))


florida_geo_sorted = florida_geo.sort_values(by='COUNTY', ascending=True)

florida_geo_sorted = florida_geo_sorted.merge(pop_data, on='COUNTY')

florida_geo_sorted[:5] #checks output of merged data (population plus county geometry data)


# In[ ]:


# Create folium map
m = folium.Map(location=[27.8, -81.7], zoom_start=6, tiles="cartodbpositron")

# Choropleth layer
folium.Choropleth(
    geo_data=florida_geo_sorted,
    name="choropleth",
    data=pop_data,
    columns=["COUNTY", "2024"],
    key_on="feature.properties.COUNTY",
    fill_color="YlGnBu",
    fill_opacity=0.7,
    line_opacity=1,
    legend_name="Population 2024",
).add_to(m)

tooltip = GeoJsonTooltip(
    fields=['COUNTY', '2024'],
    aliases=['County:', 'Population:'],
    localize=True
)
#This adjusts the style of the above popup
folium.GeoJson(
    florida_geo_sorted,
    tooltip=tooltip,
    style_function=lambda x: {'fillColor':'transparent','color':'black','weight':0.5}
).add_to(m)
m


# # Section 2: Maximum Wind Speed County During The Time Frame of Hurricane Milton

# In[4]:


#opens NetCDF file (the wind and gust data only focussed on Florida peninsula)
ds = xr.open_dataset("wind_data_oct_8-oct_12.nc")

# Get lat/ lon coordinates
lat = ds['latitude'].values
lon = ds['longitude'].values

#assigns a variable to column of data
u = ds['u10']
v = ds['v10']
g = ds['i10fg']

#Data file included u and v wind components, this calculates the wind speed based on the components
speed = np.sqrt(u**2 + v**2) * 2.23694

# Takes the maximum wind speed over time
wind = speed.max(axis=0)
wind_array = wind.values

# Takes the maximum gust over time
g1 = g* 2.23694
gust = g1.max(axis=0)
gust_array = gust.values


# In[5]:


#creates 2d array of lat/ lon points
lon2d, lat2d = np.meshgrid(lon, lat)

#turns each pair of lat and lon points into a singular geometric point object
points = [Point(xy) for xy in zip(lon2d.flatten(), lat2d.flatten())]

#creates a GeoDataFrame that matches each grid cells maximum wind speed with its corresponding geographic coordinates
gdf_netcdf = gpd.GeoDataFrame({'Max Sustained Wind Speed': wind_array.flatten()}, geometry=points, crs="EPSG:4326")

#joins the above GeoDataFrame with the data frame from section 1
joined_gdf = gpd.sjoin(gdf_netcdf, florida_geo_sorted, how="inner", op="within")

#This groups each row's data by "COUNTY" and selects the max wind speed from each group, and then sets the index as "COUNTY"
county_max_wind = joined_gdf.groupby('COUNTY')['Max Sustained Wind Speed'].max().reset_index()

#This merges the above with the dataframe from section 1, which ensures the max wind from each county is a column within that data frame
florida_geo_sorted = florida_geo_sorted.merge(county_max_wind, on='COUNTY')


# In[6]:


# Create a Folium map
m = folium.Map(location=[27.8, -81.7], zoom_start=6, tiles="cartodbpositron")

# Add county polygons colored by max wind speed
folium.Choropleth(
    geo_data=florida_geo_sorted,
    data=florida_geo_sorted,
    columns=['COUNTY', 'Max Sustained Wind Speed'],  
    key_on='feature.properties.COUNTY',
    fill_color='YlOrRd',
    fill_opacity=0.7,
    line_opacity=0.5,
    legend_name='Max Sustained Wind Speed (mph)',
    nan_fill_color='white'
).add_to(m)

#This block of code creates a pop up over each county that labels the maximum wind speed
tooltip = GeoJsonTooltip(
    fields=['COUNTY', 'Max Sustained Wind Speed'],
    aliases=['County:', 'Max Wind Speed (mph):'],
    localize=True
)
#This adjusts the style of the above popup
folium.GeoJson(
    florida_geo_sorted,
    tooltip=tooltip,
    style_function=lambda x: {'fillColor':'transparent','color':'black','weight':0.5}
).add_to(m)

m


# # Section 2.5: Maximum Gust Per County During The Time Frame of Hurricane Milton

# In[ ]:


#creates a GeoDataFrame that matches each grid cells maximum gust with its corresponding geographic coordinates
gdf_netcdf2 = gpd.GeoDataFrame({'Max Gust': gust_array.flatten()}, geometry=points, crs="EPSG:4326")

#This merges the dataframe with maximum gusts with the main dataframe
joined_gdf2 = gpd.sjoin(gdf_netcdf2, florida_geo_sorted, how="inner", op="within")

#This groups each row's data by "COUNTY" and selects the max gust speed from each group, and then sets the index as "COUNTY" 
county_max_windgust = joined_gdf2.groupby('COUNTY')['Max Gust'].max().reset_index()

#This again merges the above data frame with the main dataframe, ensuring a column includes the maximum gust in each county
florida_geo_sorted = florida_geo_sorted.merge(county_max_windgust, on='COUNTY')


# In[7]:


# Create a Folium map
m = folium.Map(location=[27.8, -81.7], zoom_start=6, tiles="cartodbpositron")

# Add county polygons colored by max gust speed
folium.Choropleth(
    geo_data=florida_geo_sorted,
    data=florida_geo_sorted,
    columns=['COUNTY', 'Max Gust'],  
    key_on='feature.properties.COUNTY',
    fill_color='YlOrRd',
    fill_opacity=0.7,
    line_opacity=0.5,
    legend_name='Max Gust (mph)',
    nan_fill_color='white'
).add_to(m)

#Creates pop up that labels each county with the maximum gust it experienced
tooltip = GeoJsonTooltip(
    fields=['COUNTY', 'Max Gust'],
    aliases=['County:', 'Max Gust (mph):'],
    localize=True
)
#Adjusts the style of the above popup
folium.GeoJson(
    florida_geo_sorted,
    tooltip=tooltip,
    style_function=lambda x: {'fillColor':'transparent','color':'black','weight':0.5}
).add_to(m)

m


# # Section 3: Wind Risk/ Exposure Analysis

# In[8]:


#population, max sustained wind, and max gust merged with counties
print(florida_geo_sorted.head(1))


# In[9]:


#Define wind bins and label of score
wind_bins = [0, 39, 73, 95, 110, 129, 156, float("inf")]
wind_labels = [1, 2, 3, 4, 5, 6, 7]

#Define population bins and label of score
pop_bins = [0, 50000, 149000, 499000, 999000, float("inf")]
pop_labels = [1, 2, 3, 4, 5]

#Assigns index values 
florida_geo_sorted["WindIndex"] = pd.cut(florida_geo_sorted["Max Sustained Wind Speed"], bins=wind_bins, labels=wind_labels).astype(int)
florida_geo_sorted["GustIndex"] = pd.cut(florida_geo_sorted["Max Gust"], bins=wind_bins, labels=wind_labels).astype(int)
florida_geo_sorted["PopIndex"] = pd.cut(florida_geo_sorted["2024"], bins=pop_bins, labels=pop_labels).astype(int)


# In[10]:


#Computes risk score 
florida_geo_sorted["WindRiskScore"] = florida_geo_sorted["WindIndex"] * florida_geo_sorted["PopIndex"]
florida_geo_sorted["GustRiskScore"] = florida_geo_sorted["GustIndex"] * florida_geo_sorted["PopIndex"]

# Creates risk category based on score
def categorize(score):
    if score <= 6:
        return "Low"
    elif score <= 12:
        return "Moderate"
    elif score <= 20:
        return "Considerable"
    elif score <= 28:
        return "High"
    else:
        return "Extreme"

#creates new column in the main data frame that includes the risk score and is categorized by the above function
florida_geo_sorted["WindRiskCategory"] = florida_geo_sorted["WindRiskScore"].apply(categorize)
florida_geo_sorted["GustRiskCategory"] = florida_geo_sorted["GustRiskScore"].apply(categorize)


# In[11]:


# Create a Folium map for maximum sustained wind speed risk
m = folium.Map(location=[27.8, -81.7], zoom_start=6, tiles="cartodbpositron")

# Add county polygons colored by risk score
folium.Choropleth(
    geo_data=florida_geo_sorted,
    data=florida_geo_sorted,
    columns=['COUNTY', 'WindRiskScore'],  
    key_on='feature.properties.COUNTY',
    fill_color='YlOrRd',
    fill_opacity=0.7,
    line_opacity=0.5,
    legend_name='Exposure Score',
    nan_fill_color='white'
).add_to(m)

#Creates pop up that shows the category of risk the county experienced
tooltip = GeoJsonTooltip(
    fields=['COUNTY', 'WindRiskCategory'],
    aliases=['County:', 'Exposure:'],
    localize=True
)
#Again adjusts the style of that pop up
folium.GeoJson(
    florida_geo_sorted,
    tooltip=tooltip,
    style_function=lambda x: {'fillColor':'transparent','color':'black','weight':0.5}
).add_to(m)

m


# # Section 3.5: Gust Risk/ Exposure Analysis

# In[12]:


# Create a Folium map for maximum gust speed risk
m = folium.Map(location=[27.8, -81.7], zoom_start=6, tiles="cartodbpositron")

# Add county polygons colored by risk score
folium.Choropleth(
    geo_data=florida_geo_sorted,
    data=florida_geo_sorted,
    columns=['COUNTY', 'GustRiskScore'],  
    key_on='feature.properties.COUNTY',
    fill_color='YlOrRd',
    fill_opacity=0.7,
    line_opacity=0.5,
    legend_name='Exposure Score',
    nan_fill_color='white'
).add_to(m)

#Creates pop up that shows the category of risk the county experienced
tooltip = GeoJsonTooltip(
    fields=['COUNTY', 'GustRiskCategory'],
    aliases=['County:', 'Exposure:'],
    localize=True
)
#Again adjusts the style of that pop up
folium.GeoJson(
    florida_geo_sorted,
    tooltip=tooltip,
    style_function=lambda x: {'fillColor':'transparent','color':'black','weight':0.5}
).add_to(m)

m


# # Conclusion:
# By integrating gridded wind speed data and county population statistics, this project identified the counties that were exposed to the most severe winds during Hurricane Milton. The results show that counties along the coasts experienced the most severe winds, adding population density amplifies the exposure to those winds. This type of analysis can help prioritize counties that experience more severe winds and have a higher population, which increases the county's vulnerability. Future work could include additions of building characteristics and storm frequency to build on this exposure metric. 

# In[ ]:





# In[ ]:




