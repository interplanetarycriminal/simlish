"""WGS84 geodesy from published formulas: geodetic, ECEF, local ENU and UTM. numpy only, vectorized.

UTM uses the Kruger series in the third flattening n to order 6, in the form of Karney (2011).
Angles are degrees at the interface. Heights are ellipsoidal meters unless the caller says otherwise.
"""
import numpy as np

A = 6378137.0
F = 1 / 298.257223563
B = A * (1 - F)
E2 = F * (2 - F)          # first eccentricity squared
EP2 = E2 / (1 - E2)       # second eccentricity squared
K0 = 0.9996


def _rad(*xs):
    return [np.radians(np.asarray(x, float)) for x in xs]


def prime_vertical(lat):
    s = np.sin(np.radians(lat))
    return A / np.sqrt(1 - E2 * s * s)


def meridian_radius(lat):
    s = np.sin(np.radians(lat))
    return A * (1 - E2) / (1 - E2 * s * s) ** 1.5


def meters_per_degree(lat):
    """Local length of one degree of latitude and one degree of longitude on the ellipsoid."""
    return meridian_radius(lat) * np.pi / 180, prime_vertical(lat) * np.cos(np.radians(lat)) * np.pi / 180


def geodetic_to_ecef(lat, lon, h=0.0):
    p, l = _rad(lat, lon)
    n = prime_vertical(lat)
    h = np.asarray(h, float)
    return np.stack(np.broadcast_arrays((n + h) * np.cos(p) * np.cos(l), (n + h) * np.cos(p) * np.sin(l), (n * (1 - E2) + h) * np.sin(p)), -1)


def ecef_to_geodetic(xyz):
    xyz = np.asarray(xyz, float)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    p = np.hypot(x, y)
    beta = np.arctan2(z * A, p * B)        # Bowring start on the reduced latitude, then a few rounds
    for _ in range(5):
        lat = np.arctan2(z + EP2 * B * np.sin(beta) ** 3, p - E2 * A * np.cos(beta) ** 3)
        beta = np.arctan2((1 - F) * np.sin(lat), np.cos(lat))
    s, c = np.sin(lat), np.cos(lat)
    h = p * c + z * s - A * np.sqrt(1 - E2 * s * s)   # stable at the poles and the equator
    return np.degrees(lat), np.degrees(np.arctan2(y, x)), h


def enu_rotation(lat0, lon0):
    """Rows are the east, north and up unit vectors in ECEF."""
    p, l = np.radians(lat0), np.radians(lon0)
    sp, cp, sl, cl = np.sin(p), np.cos(p), np.sin(l), np.cos(l)
    return np.array([[-sl, cl, 0], [-sp * cl, -sp * sl, cp], [cp * cl, cp * sl, sp]])


def ecef_to_enu(xyz, lat0, lon0, h0=0.0):
    return (np.asarray(xyz, float) - geodetic_to_ecef(lat0, lon0, h0)) @ enu_rotation(lat0, lon0).T


def enu_to_ecef(enu, lat0, lon0, h0=0.0):
    return np.asarray(enu, float) @ enu_rotation(lat0, lon0) + geodetic_to_ecef(lat0, lon0, h0)


def geodetic_to_enu(lat, lon, h, lat0, lon0, h0=0.0):
    return ecef_to_enu(geodetic_to_ecef(lat, lon, h), lat0, lon0, h0)


def enu_to_geodetic(enu, lat0, lon0, h0=0.0):
    return ecef_to_geodetic(enu_to_ecef(enu, lat0, lon0, h0))


def enu_ground(x, y, lat0, lon0, h0=0.0, rounds=6):
    """Latitude, longitude and tangent-plane up of the surface at ellipsoidal height h0 above local (x, y)."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    z = np.zeros_like(x)
    for _ in range(rounds):
        lat, lon, h = enu_to_geodetic(np.stack([x, y, z], -1), lat0, lon0, h0)
        z = z - (h - h0)
    return lat, lon, z


# ----------------------------------------------------------------------------- UTM

_n = F / (2 - F)
_n2, _n3, _n4, _n5, _n6 = (_n ** k for k in range(2, 7))
RECT = A / (1 + _n) * (1 + _n2 / 4 + _n4 / 64 + _n6 / 256)   # rectifying radius
ALPHA = (_n / 2 - 2 * _n2 / 3 + 5 * _n3 / 16 + 41 * _n4 / 180 - 127 * _n5 / 288 + 7891 * _n6 / 37800,
         13 * _n2 / 48 - 3 * _n3 / 5 + 557 * _n4 / 1440 + 281 * _n5 / 630 - 1983433 * _n6 / 1935360,
         61 * _n3 / 240 - 103 * _n4 / 140 + 15061 * _n5 / 26880 + 167603 * _n6 / 181440,
         49561 * _n4 / 161280 - 179 * _n5 / 168 + 6601661 * _n6 / 7257600,
         34729 * _n5 / 80640 - 3418889 * _n6 / 1995840,
         212378941 * _n6 / 319334400)
BETA = (_n / 2 - 2 * _n2 / 3 + 37 * _n3 / 96 - _n4 / 360 - 81 * _n5 / 512 + 96199 * _n6 / 604800,
        _n2 / 48 + _n3 / 15 - 437 * _n4 / 1440 + 46 * _n5 / 105 - 1118711 * _n6 / 3870720,
        17 * _n3 / 480 - 37 * _n4 / 840 - 209 * _n5 / 4480 + 5569 * _n6 / 90720,
        4397 * _n4 / 161280 - 11 * _n5 / 504 - 830251 * _n6 / 7257600,
        4583 * _n5 / 161280 - 108847 * _n6 / 3991680,
        20648693 * _n6 / 638668800)


def utm_zone(lat, lon):
    """Zone number with the Norway and Svalbard exceptions. Raises outside 80 S to 84 N."""
    if not -80 <= lat <= 84:
        raise ValueError(f"UTM is defined from 80 S to 84 N, not at {lat}")
    lon = (lon + 180) % 360 - 180
    zone = min(60, int((lon + 180) // 6) + 1)
    if 56 <= lat < 64 and 3 <= lon < 12:
        zone = 32
    if 72 <= lat <= 84 and 0 <= lon < 42:
        zone = 31 if lon < 9 else 33 if lon < 21 else 35 if lon < 33 else 37
    return zone


def central_meridian(zone):
    return 6 * zone - 183


def _taup(tau):
    """Tangent of the conformal latitude from the tangent of the geodetic latitude."""
    e = np.sqrt(E2)
    sigma = np.sinh(e * np.arctanh(e * tau / np.hypot(1, tau)))
    return tau * np.hypot(1, sigma) - sigma * np.hypot(1, tau)


def tm_forward(lat, lon, lon0, k0=K0):
    """Transverse Mercator northing and easting from the equator and central meridian, scale and convergence."""
    tau = np.tan(np.radians(np.asarray(lat, float)))
    lam = np.radians((np.asarray(lon, float) - lon0 + 180) % 360 - 180)
    tp = _taup(tau)
    z = np.arctan2(tp, np.cos(lam)) + 1j * np.arcsinh(np.sin(lam) / np.hypot(tp, np.cos(lam)))
    zeta, dz = z, np.ones_like(z)
    for j, a in enumerate(ALPHA, 1):
        zeta = zeta + a * np.sin(2 * j * z)
        dz = dz + 2 * j * a * np.cos(2 * j * z)
    gamma = np.degrees(np.arctan2(tp * np.tan(lam), np.hypot(1, tp)) - np.angle(dz))
    scale = k0 * RECT / A * np.abs(dz) * np.sqrt(1 + ((1 - F) * tau) ** 2) / np.hypot(tp, np.cos(lam))
    return k0 * RECT * zeta.real, k0 * RECT * zeta.imag, scale, gamma


def tm_inverse(north, east, lon0, k0=K0):
    zeta = (np.asarray(north, float) + 1j * np.asarray(east, float)) / (k0 * RECT)
    z = zeta
    for j, b in enumerate(BETA, 1):
        z = z - b * np.sin(2 * j * zeta)
    xip, etap = z.real, z.imag
    tp = np.sin(xip) / np.hypot(np.sinh(etap), np.cos(xip))
    lam = np.arctan2(np.sinh(etap), np.cos(xip))
    tau = tp / (1 - E2)
    for _ in range(6):   # Newton on the conformal latitude
        ti = _taup(tau)
        tau = tau + (tp - ti) / np.hypot(1, ti) * (1 + (1 - E2) * tau * tau) / ((1 - E2) * np.hypot(1, tau))
    return np.degrees(np.arctan(tau)), np.degrees(lam) + lon0


def utm_forward(lat, lon, zone=None, hemisphere=None):
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    if zone is None:
        zone = utm_zone(float(lat.flat[0]), float(lon.flat[0]))
    south = (float(lat.flat[0]) < 0) if hemisphere is None else hemisphere == "S"
    north, east, scale, gamma = tm_forward(lat, lon, central_meridian(zone))
    return {"easting": east + 500000.0, "northing": north + (10000000.0 if south else 0.0), "zone": zone,
            "hemisphere": "S" if south else "N", "scale": scale, "convergence_deg": gamma, "epsg": (32700 if south else 32600) + zone}


def utm_inverse(easting, northing, zone, hemisphere):
    return tm_inverse(np.asarray(northing, float) - (10000000.0 if hemisphere == "S" else 0.0),
                      np.asarray(easting, float) - 500000.0, central_meridian(zone))


def utm_of_epsg(epsg):
    """(zone, hemisphere) of a WGS84 UTM EPSG code, or None."""
    if 32601 <= epsg <= 32660:
        return epsg - 32600, "N"
    if 32701 <= epsg <= 32760:
        return epsg - 32700, "S"
    return None
