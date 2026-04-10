Data Source Summary 
- 
- My date source is the Open-Meteo Weather API. It set to access the current temperature every 15 minutes in Charlottesville, VA. The API has access to other current/hourly weather metrics such as wind speed, precipitation or cloud cover
  - https://open-meteo.com/en/docs

an explanation of the process you are scheduling in your application
The Process I'm Scheduling
- 
- The process I'm a shceduling is a Data Pipeline through a Kubernetes host on AWS. It's set to access the Open-Meteo Weather API every 15 and retrieve the current temperature at the set longitude+latitude(Charlottesville, VA). After retrieving the weather, it logs the temperature in the data.csv and adds a point to the plot.png lineplot. Then it publishes these files to the S3 website. 


Description of output Data and Plot.
- 
- The data.csv outputs a log with 5 columns:
  - temperature (in celsius)
  - id (for the mongoDB partition)
  - longitude
  - latitude
  - timestamp
- The plot.png file is a lineplot of the developing temperatures with data points for every 15 minutes 
