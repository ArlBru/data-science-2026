"""NumPy broadcasting: every collision against every city, with no Python loop.

Shapes are the whole trick. A column of n collision latitudes has shape (n, 1); a row of m city
latitudes has shape (1, m). Any arithmetic between them broadcasts to (n, m): one cell per
(collision, city) pair.
"""

from __future__ import annotations

import numpy as np

EARTH_RADIUS_KM = 6371.0088  # mean Earth radius (IUGG)


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Great-circle distance in km. Inputs in degrees; any shapes that broadcast together.

    d = 2R arcsin( sqrt( sin²(Δφ/2) + cos φ1 cos φ2 sin²(Δλ/2) ) )
    """
    phi1, lam1, phi2, lam2 = (
        np.radians(np.asarray(x, dtype=float)) for x in (lat1, lon1, lat2, lon2)
    )
    a = (
        np.sin((phi2 - phi1) / 2) ** 2
        + np.cos(phi1) * np.cos(phi2) * np.sin((lam2 - lam1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def distance_matrix(lat, lon, site_lat, site_lon) -> np.ndarray:
    """(n, m) distances from n points to m sites: the (n, 1) and (1, m) shapes broadcast."""
    lat, lon = np.asarray(lat, float)[:, None], np.asarray(lon, float)[:, None]
    site_lat, site_lon = np.asarray(site_lat, float)[None, :], np.asarray(site_lon, float)[None, :]
    return haversine_km(lat, lon, site_lat, site_lon)


def nearest_site(lat, lon, sites: dict[str, tuple[float, float]]) -> tuple[np.ndarray, np.ndarray]:
    """For each point, the name of its nearest site and the distance to it in km.

    Points with a missing coordinate (NaN) get the name "" and the distance NaN.
    """
    names = np.array(list(sites))
    coords = np.array(list(sites.values()))
    dist = distance_matrix(lat, lon, coords[:, 0], coords[:, 1])
    missing = np.isnan(dist).any(axis=1)
    best = np.argmin(np.where(np.isnan(dist), np.inf, dist), axis=1)
    km = dist[np.arange(len(best)), best]
    return np.where(missing, "", names[best]), np.where(missing, np.nan, km)


def distance_matrix_loop(lat, lon, site_lat, site_lon) -> np.ndarray:
    """The same matrix with two Python loops: the version broadcasting replaces (for timing)."""
    out = np.empty((len(lat), len(site_lat)))
    for i, (a, b) in enumerate(zip(lat, lon, strict=True)):
        for j, (c, d) in enumerate(zip(site_lat, site_lon, strict=True)):
            out[i, j] = haversine_km(a, b, c, d)
    return out
