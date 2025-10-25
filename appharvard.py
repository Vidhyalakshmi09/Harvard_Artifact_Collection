import streamlit as st
import pandas as pd
import pymysql
import requests

# Constants
API_KEY = "76fc507d-66dd-44b8-b5eb-c350f65fa1c7"
API_URL = "https://api.harvardartmuseums.org/object"

# SQL Connection
def connect_db():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="Root",
        database="museum_data",
        autocommit=True
    )

# Fetch records from API with pagination
def fetch_data(classification, max_records=2500):
    all_data = []
    page = 1
    while len(all_data) < max_records:
        params = {
            "apikey": API_KEY,
            "size": 100,
            "page": page,
            "classification": classification
        }
        response = requests.get(API_URL, params=params)
        if response.status_code != 200:
            break
        data = response.json()
        records = data.get("records", [])
        if not records:
            break
        all_data.extend(records)
        page += 1
    return all_data[:max_records]

# Parse data
def parse_data(records):
    metadata, media, colors = [], [], []
    for i in records:
        metadata.append(dict(
            id=i['id'],
            title=i['title'],
            culture=i['culture'],
            period=i['period'],
            century=i['century'],
            medium=i['medium'],
            dimensions=i['dimensions'],
            description=i['description'],
            department=i['department'],
            classification=i['classification'],
            accessionyear=i['accessionyear'],
            accessionmethod=i['accessionmethod']
        ))
        media.append(dict(
            objectid=i['objectid'],
            imagecount=i['imagecount'],
            mediacount=i['mediacount'],
            colorcount=i['colorcount'],
            rank=i['rank'],
            datebegin=i['datebegin'],
            dateend=i['dateend']
        ))
        color_details = i.get('colors')
        if color_details:
            for j in color_details:
                colors.append(dict(
                    objectid=i['objectid'],
                    color=j['color'],
                    spectrum=j['spectrum'],
                    hue=j['hue'],
                    percent=j['percent'],
                    css3=j['css3']
                ))
    return metadata, media, colors

# Insert data into MySQL
def insert_data(metadata, media, colors):
    db = connect_db()
    cursor = db.cursor()

    meta_sql = """INSERT IGNORE INTO artifact_metadata VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"""
    for m in metadata:
        values = tuple(m.values())
        cursor.execute(meta_sql, values)

    media_sql = """INSERT IGNORE INTO artifact_media VALUES (%s,%s,%s,%s,%s,%s,%s)"""
    for m in media:
        values = tuple(m.values())
        cursor.execute(media_sql, values)

    color_sql = """INSERT IGNORE INTO artifact_colors VALUES (%s,%s,%s,%s,%s,%s)"""
    for c in colors:
        values = tuple(c.values())
        cursor.execute(color_sql, values)

    db.commit()
    cursor.close()
    db.close()

# Queries
QUERIES = {
    "Artifacts from 11th century & Byzantine culture":
        "SELECT title FROM artifact_metadata WHERE century = '11th century' AND culture = 'Byzantine'",

    "Distinct Cultures":
        "SELECT DISTINCT culture FROM artifact_metadata",

    "Artifacts from Archaic Period":
        "SELECT title FROM artifact_metadata WHERE period = 'Archaic Period'",

    "Recent Accessions by Year":
        "SELECT title, accessionyear FROM artifact_metadata ORDER BY accessionyear DESC",

    "Artifact Count by Department":
        "SELECT COUNT(title) AS count, department FROM artifact_metadata GROUP BY department",

    "Artifacts with More Than One Image":
        """
        SELECT d.title, m.imagecount
        FROM artifact_media m
        JOIN artifact_metadata d ON m.objectid = d.id
        WHERE m.imagecount > 1
        ORDER BY m.imagecount DESC
        """,
    
    "Average Artifact Rank":
        "SELECT AVG(`rank`) AS average_rank FROM artifact_media",

    "Artifacts where Color Count > Media Count":
        """
        SELECT title FROM artifact_media 
        JOIN artifact_metadata ON artifact_media.objectid = artifact_metadata.id 
        WHERE colorcount > mediacount
        """,

    "Artifacts from 1500 to 1600":
        """
        SELECT a.objectid, a.title FROM artifact_metadata a 
        JOIN artifact_media b ON a.id = b.objectid 
        WHERE b.datebegin BETWEEN 1500 AND 1600
        """,

    "Count of Artifacts with No Media":
        "SELECT COUNT(*) AS no_media_count FROM artifact_media WHERE mediacount = 0",

    "Distinct Hues":
        "SELECT DISTINCT hue FROM artifact_colors",

    "Top 5 Most Common Colors":
        """
        SELECT color, COUNT(*) AS frequency
        FROM artifact_colors
        GROUP BY color
        ORDER BY frequency DESC
        LIMIT 5
        """,
    "What is the average coverage percentage for each hue":
        """
        SELECT hue, AVG(percent) AS average_coverage
        FROM artifact_colors
        GROUP BY hue
        ORDER BY average_coverage DESC
        """,  
    "List all colors used for a given artifact ID":
        "SELECT color FROM artifact_colors",

    "What is the total number of color entries in the dataset": 
        "SELECT COUNT(*) AS total_colors FROM artifact_colors",

    "List artifact titles and hues for all artifacts belonging to the Byzantine culture.":
        """
        SELECT d.title, c.hue
        FROM artifact_metadata d
        JOIN artifact_colors c ON d.id = c.objectid
        WHERE d.culture = 'Byzantine'
        """,

    "List each artifact title with its associated hues.":
        """
        SELECT d.title, c.hue
        FROM artifact_metadata d
        JOIN artifact_colors c ON d.id = c.objectid
        ORDER BY d.title
        """  ,

    "Get artifact titles, cultures, and media ranks where the period is not null":
        """
        SELECT d.title, d.culture, m.rank
        FROM artifact_metadata d
        JOIN artifact_media m ON d.id = m.objectid
        WHERE d.period IS NOT NULL
        """,

    "Find artifact titles ranked in the top 10 that include the color hue Grey":
        """
        SELECT d.title
        FROM artifact_media m
        JOIN artifact_metadata d ON m.objectid = d.id
        JOIN artifact_colors c ON d.id = c.objectid
        WHERE c.hue = 'Grey'
        GROUP BY d.title, m.rank
        ORDER BY m.rank DESC
        LIMIT 10
        """,

    "How many artifacts exist per classification, and what is the average media count for each?":
        """
        SELECT d.classification, COUNT(*) AS artifact_count, AVG(m.mediacount) AS avg_mediacount
        FROM artifact_metadata d
        LEFT JOIN artifact_media m ON d.id = m.objectid
        GROUP BY d.classification
        ORDER BY artifact_count DESC
        """,

    "Top 5 cultures by number of artifacts":
        """
        SELECT culture, COUNT(*) AS artifact_count
        FROM artifact_metadata
        GROUP BY culture
        ORDER BY artifact_count DESC
        LIMIT 5
        """,

    "Most common hues":
        """
        SELECT hue, COUNT(*) AS frequency
        FROM artifact_colors
        GROUP BY hue
        ORDER BY frequency DESC
        """,


    "Artifact with zero image and media file":
        """
        SELECT md.title, m.imagecount, m.mediacount
        FROM artifact_metadata md
        JOIN artifact_media m ON md.id = m.objectid
        WHERE m.imagecount = 0 AND m.mediacount = 0
        """,

    "Artifacts created before year 1000":
        """
        SELECT md.title, m.datebegin
        FROM artifact_metadata md
        JOIN artifact_media m ON md.id = m.objectid
        WHERE m.datebegin > 0 AND m.datebegin < 1000
        ORDER BY m.datebegin
        """,

    "Average color count per culture":
        """
        SELECT md.culture, AVG(m.colorcount) AS avg_colorcount
        FROM artifact_metadata md
        JOIN artifact_media m ON md.id = m.objectid
        GROUP BY md.culture
        ORDER BY avg_colorcount DESC
        """,

    "Top 5 CSS3 colors used in artifacts":
        """
        SELECT css3, COUNT(*) AS usage_count
        FROM artifact_colors
        GROUP BY css3
        ORDER BY usage_count DESC
        LIMIT 5
        """,

    "Artifacts with highest rank values":
        """
        SELECT md.title, m.rank
        FROM artifact_metadata md
        JOIN artifact_media m ON md.id = m.objectid
        ORDER BY m.rank DESC
        LIMIT 10
        """,

    "Classifications with most missing medium":
        """
        SELECT classification, COUNT(*) AS missing_medium
        FROM artifact_metadata
        WHERE medium IS NULL OR TRIM(medium) = ''
        GROUP BY classification
        ORDER BY missing_medium DESC
        """,

    "Average percent coverage per CSS3 color":
        """
        SELECT css3, AVG(percent) AS avg_percent
        FROM artifact_colors
        GROUP BY css3
        ORDER BY avg_percent DESC
        """,

    "Artifacts with the widest date range":
        """
        SELECT md.title, (m.dateend - m.datebegin) AS daterange
        FROM artifact_metadata md
        JOIN artifact_media m ON md.id = m.objectid
        WHERE m.dateend > m.datebegin
        ORDER BY daterange DESC
        LIMIT 10
        """,

    "Artifacts with the highest color coverage (sum of percent)":
        """
        SELECT objectid, SUM(percent) AS total_coverage
        FROM artifact_colors
        GROUP BY objectid
        ORDER BY total_coverage DESC
        LIMIT 10
        """,

    "Artifacts that use more than 3 distinct hues":
        """
        SELECT objectid, COUNT(DISTINCT hue) AS hue_count
        FROM artifact_colors
        GROUP BY objectid
        HAVING hue_count > 3
        ORDER BY hue_count DESC
        """        


    







}

# Streamlit App Layout
st.title("🎨 Harvard Art Museum Explorer")
st.markdown("""
### Instructions:
- Choose a classification to explore.
- Collect and store 2500+ artifacts using API.
- Store and query data using MySQL.
""")


# 1. Dropdown to Select Classification
classification = st.selectbox(
    "Select Classification to Fetch",
    ["Coins", "Paintings", "Drawings",  "Prints", "Sculpture""Accessories (non-art)","Photographs",
      "Vessels","Textile Arts","Archival Material","Fragments","Manuscripts","Seals","Straus Materials" ]

)

# Session states
if 'fetched_data' not in st.session_state:
    st.session_state.fetched_data = []

# 2. Buttons
if st.button("📥 Collect Data"):
    with st.spinner("Fetching data..."):
        records = fetch_data(classification)
        st.session_state.fetched_data = records
        st.success(f"Fetched {len(records)} records for classification '{classification}'.")

if st.button("👁 Show Data"):
    if st.session_state.fetched_data:
        meta, media, colors = parse_data(st.session_state.fetched_data)
        st.dataframe(pd.DataFrame(meta))
        st.dataframe(pd.DataFrame(media))
        st.dataframe(pd.DataFrame(colors))
    else:
        st.warning("No data collected yet. Please click 'Collect Data'.")

if st.button("💾 Insert into SQL"):
    if st.session_state.fetched_data:
        meta, media, colors = parse_data(st.session_state.fetched_data)
        insert_data(meta, media, colors)
        st.success("Data inserted into MySQL database successfully.")
    else:
        st.warning("No data to insert. Fetch data first.")

# 3. Query Section
st.subheader("🔎 Query & Visualization")

selected_query = st.selectbox("Choose a Query", list(QUERIES.keys()))

if st.button("▶️ Run Query"):
    db = connect_db()
    cursor = db.cursor()
    sql = QUERIES[selected_query]
    cursor.execute(sql)
    data = cursor.fetchall()
    df = pd.DataFrame(data, columns=[col[0] for col in cursor.description])
    st.dataframe(df)


    cursor.close()
    db.close()
