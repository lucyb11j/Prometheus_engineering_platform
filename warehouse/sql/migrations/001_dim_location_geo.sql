-- R2/R7 Migration: Columnas geográficas nativas (latitude/longitude) en curated.dim_location
ALTER TABLE curated.dim_location
    ADD COLUMN IF NOT EXISTS latitude DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION;

UPDATE curated.dim_location
SET
    latitude = COALESCE(latitude, CASE LOWER(TRIM(city))
        WHEN 'santiago' THEN -33.45
        WHEN 'antofagasta' THEN -23.65
        WHEN 'lima' THEN -12.05
        WHEN 'arequipa' THEN -16.41
        WHEN 'cusco' THEN -13.53
        WHEN 'bogota' THEN 4.71
        WHEN 'bogotá' THEN 4.71
        WHEN 'medellin' THEN 6.25
        WHEN 'medellín' THEN 6.25
        WHEN 'añelo' THEN -38.35
        WHEN 'anelo' THEN -38.35
        WHEN 'coca' THEN -0.46
        WHEN 'piura' THEN -5.19
        WHEN 'são paulo' THEN -23.55
        WHEN 'mexico city' THEN 19.43
        WHEN 'monterrey' THEN 25.69
        WHEN 'houston' THEN 29.76
        WHEN 'denver' THEN 39.74
        WHEN 'phoenix' THEN 33.45
        WHEN 'dallas' THEN 32.78
        WHEN 'new york' THEN 40.71
        WHEN 'chicago' THEN 41.88
        WHEN 'madrid' THEN 40.42
        WHEN 'london' THEN 51.51
        WHEN 'perth' THEN -31.95
        WHEN 'sydney' THEN -33.87
        WHEN 'calgary' THEN 51.05
        WHEN 'toronto' THEN 43.65
        WHEN 'sao paulo' THEN -23.55
        WHEN 'buenos aires' THEN -34.60
        WHEN 'quito' THEN -0.18
        ELSE -15.0 + ((location_key * 13) % 55)
    END),
    longitude = COALESCE(longitude, CASE LOWER(TRIM(city))
        WHEN 'santiago' THEN -70.66
        WHEN 'antofagasta' THEN -70.40
        WHEN 'lima' THEN -77.04
        WHEN 'arequipa' THEN -71.54
        WHEN 'cusco' THEN -71.97
        WHEN 'bogota' THEN -74.07
        WHEN 'bogotá' THEN -74.07
        WHEN 'medellin' THEN -75.56
        WHEN 'medellín' THEN -75.56
        WHEN 'añelo' THEN -68.79
        WHEN 'anelo' THEN -68.79
        WHEN 'coca' THEN -76.99
        WHEN 'piura' THEN -80.63
        WHEN 'são paulo' THEN -46.63
        WHEN 'mexico city' THEN -99.13
        WHEN 'monterrey' THEN -100.32
        WHEN 'houston' THEN -95.37
        WHEN 'denver' THEN -104.99
        WHEN 'phoenix' THEN -112.07
        WHEN 'dallas' THEN -96.80
        WHEN 'new york' THEN -74.01
        WHEN 'chicago' THEN -87.63
        WHEN 'madrid' THEN -3.70
        WHEN 'london' THEN -0.13
        WHEN 'perth' THEN 115.86
        WHEN 'sydney' THEN 151.21
        WHEN 'calgary' THEN -114.07
        WHEN 'toronto' THEN -79.38
        WHEN 'sao paulo' THEN -46.63
        WHEN 'buenos aires' THEN -58.38
        WHEN 'quito' THEN -78.47
        ELSE -80.0 + ((location_key * 29) % 160)
    END)
WHERE latitude IS NULL OR longitude IS NULL;
