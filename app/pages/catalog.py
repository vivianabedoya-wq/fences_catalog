import os
import base64
import json
import inspect
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Fence Catalog", page_icon="🧱", layout="wide")

from dotenv import load_dotenv
from app.services.main_services import (
    get_fence_info_by_grade,
    get_grades_by_fence,
    get_colors_by_fence_and_grade,
    get_latches_per_material,
    get_caps_per_material,
)

load_dotenv()


# ---------- Global CSS & tiny helpers ----------
st.markdown("""
<style>
.ctr { text-align:center; }

/* Todas las imágenes dentro de columnas: que nunca se deformen */
[data-testid="column"] img {
    max-width: 100% !important;
    height: auto !important;
    display: block;
}

/* Imágenes específicas de latches y caps */
.latch-cap-img-wrapper img {
    /* En escritorio: no más de 260px de ancho */
    max-width: 260px !important;
    height: auto !important;
    margin: 0 auto;               /* centradas */
    display: block;
}

/* En pantallas pequeñas (tablets / móviles) las hacemos aún más pequeñas */
@media (max-width: 768px) {
    .latch-cap-img-wrapper img {
        max-width: 200px !important;
    }
}
</style>
""", unsafe_allow_html=True)



def center_md(html: str):

    st.markdown(f"<div class='ctr'>{html}</div>", unsafe_allow_html=True)


# ---------- Image utilities ----------
def _is_like_null_str(s: str) -> bool:
    return s.strip() == "" or s.strip().lower() in {"null", "none", "nan"}


def _resolve_local_path(p: str) -> str | None:
    if not p or not isinstance(p, str):
        return None
    if os.path.isabs(p) and os.path.exists(p):
        return p
    candidates = [
        p,
        os.path.join(os.getcwd(), p),
        os.path.join(os.getcwd(), "assets", p),
    ]
    this_dir = os.path.dirname(__file__) if "__file__" in globals() else None
    if this_dir:
        candidates += [
            os.path.join(this_dir, p),
            os.path.join(this_dir, "assets", p),
        ]
    for c in candidates:
        try:
            if os.path.exists(c):
                return c
        except Exception:
            pass
    return None


def _is_valid_image_source(x: object) -> bool:
    if x is None:
        return False
    if isinstance(x, (bytes, bytearray)):
        return True
    if isinstance(x, str):
        s = x.strip()
        if _is_like_null_str(s):
            return False
        if s.startswith(("http://", "https://", "data:image/")):
            return True
        return _resolve_local_path(s) is not None
    return True


@st.cache_data(show_spinner=False)
def _from_data_uri(data_uri: str) -> bytes | None:

    try:
        if not data_uri.startswith("data:image/"):
            return None
        _, b64 = data_uri.split(",", 1)
        return base64.b64decode(b64)
    except Exception:
        return None


def _image_to_displayable(obj: object) -> bytes | str | None:
    if obj is None:
        return None
    if isinstance(obj, (bytes, bytearray)):
        return obj
    if isinstance(obj, str):
        s = obj.strip()
        if _is_like_null_str(s):
            return None
        if s.startswith("data:image/"):
            data = _from_data_uri(s)
            return data
        if s.startswith(("http://", "https://")):
            return s
        resolved = _resolve_local_path(s)
        return resolved
    return obj


_SIG_IMAGE = inspect.signature(st.image)
_HAS_USE_CONTAINER = "use_container_width" in _SIG_IMAGE.parameters
_HAS_USE_COLUMN = "use_column_width" in _SIG_IMAGE.parameters


def _render_image_compat(img_obj, *, width=None, fill=False):
    if fill:
        if _HAS_USE_CONTAINER:
            st.image(img_obj, use_container_width=True)
        elif _HAS_USE_COLUMN:
            st.image(img_obj, use_column_width=True)
        else:
            st.image(img_obj)
    else:
        if width is not None:
            st.image(img_obj, width=width)
        else:
            st.image(img_obj)


def _safe_show_image(src: object, fallback: object = None, *, width=None, fill=False):
    disp = _image_to_displayable(src)
    if disp is None and fallback is not None:
        disp = _image_to_displayable(fallback)
    if disp is not None:
        _render_image_compat(disp, width=width, fill=fill)
    else:
        st.info("No image available.")


def _fmt(v) -> str:
    try:
        if v is None:
            return ""
        if isinstance(v, float) and pd.isna(v):
            return ""
        return str(v)
    except Exception:
        return ""


def _format_price(s: str) -> str:

    if not s:
        return ""
    try:
        n = float(s.replace("$", "").replace(",", ""))
        return f"${n:,.2f}"
    except Exception:
        return s


@st.cache_data(show_spinner=False)
def load_list_env(key: str, default=None):

    raw = os.getenv(key, "")
    if not raw:
        try:
            val = st.secrets[key]
            if isinstance(val, list):
                return [str(x).strip() for x in val]
            raw = str(val)
        except Exception:
            return default or []

    raw = raw.strip()
    if not raw:
        return default or []

    try:
        val = json.loads(raw)
        if isinstance(val, list):
            return [str(x).strip() for x in val]
        return [str(val)]
    except json.JSONDecodeError:
        pass

    cleaned = raw
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    cleaned = cleaned.replace("'", "").replace('"', "")

    return [s.strip() for s in cleaned.split(",") if s.strip()]


@st.cache_data(show_spinner=False)
def get_constants():
    return {
        "MATERIALS": load_list_env("MATERIALS", []),
        "VINYL": load_list_env("VINYL", []),
        "CHAINLINK": ["Vinyl Mini Mesh", "Vinyl Coated", "Galvanized"],
        "ALUMINUM": load_list_env("ALUMINUM", []),
        "WOOD": load_list_env("WOOD", []),
        "TREX": load_list_env("TREX", []),
        "MIX": load_list_env("MIX", []),
        "NOT_AVAILABLE": os.getenv("NOT_AVAILABLE"),
        "LOGO": os.getenv("LOGO"),
    }


def select_fences_by_material(material: str, consts: dict):
    if material == "Vinyl":
        return consts["VINYL"]
    if material == "Aluminum":
        return consts["ALUMINUM"]
    if material == "Chain Link":
        return consts["CHAINLINK"]
    if material == "Wood":
        return consts["WOOD"]
    if material == "Mix Materials":
        return consts["MIX"]
    return consts["TREX"]  


# ---------- Cached service ----------
@st.cache_data(show_spinner=False, ttl=3600)
def cached_get_grades_by_fence(fence: str):
    return get_grades_by_fence(fence)


@st.cache_data(show_spinner=False, ttl=3600)
def cached_get_colors_by_fence_and_grade(fence: str, grade: str, material: str):
    return get_colors_by_fence_and_grade(fence, grade, material)


@st.cache_data(show_spinner=False, ttl=3600)
def cached_get_fence_info_by_grade(fence: str, material: str, grade: str, color: str):
    return get_fence_info_by_grade(fence, material, grade, color)


@st.cache_data(show_spinner=False, ttl=3600)
def cached_get_latches_per_material(material: str):
    df = get_latches_per_material(material)
    return df.to_dict(orient="records") if df is not None else []


@st.cache_data(show_spinner=False, ttl=3600)
def cached_get_caps_per_material(material: str):
    df = get_caps_per_material(material)
    return df.to_dict(orient="records") if df is not None else []


# ---------- Main view ----------
def view():
    consts = get_constants()

    materials = consts.get("MATERIALS") or []
    if not materials:
        st.error(
            "No materials configured. Define the env var MATERIALS (JSON: "
            "[\"Vinyl\",\"Aluminum\",...] or CSV: Vinyl, Aluminum, ...) in Render."
        )
        with st.expander("Debug ENV (safe)"):
            st.write({
                "MATERIALS_set": bool(os.getenv("MATERIALS")),
                "VINYL_set": bool(os.getenv("VINYL")),
                "ALUMINUM_set": bool(os.getenv("ALUMINUM")),
                "WOOD_set": bool(os.getenv("WOOD")),
                "TREX_set": bool(os.getenv("TREX")),
                "MIX_set": bool(os.getenv("MIX")),
                "LOGO_set": bool(os.getenv("LOGO")),
                "NOT_AVAILABLE_set": bool(os.getenv("NOT_AVAILABLE")),
            })
        st.stop()

    raw_fallback = consts.get("NOT_AVAILABLE")
    fence_img_fallback = raw_fallback if _is_valid_image_source(raw_fallback) else None
    logo = consts.get("LOGO")

    container = st.container(border=True)
    with container:
        # --- Header ---
        top = st.container(border=True)
        with top:
            c1, c2 = st.columns(2)
            with c1:
                if _is_valid_image_source(logo):
                    _safe_show_image(logo, fill=False)
            with c2:
                st.markdown(
                    "<h1 style='color: rgba(130, 19, 2, 1.0);'>Fence Catalog</h1>",
                    unsafe_allow_html=True
                )

        # --- Search controls ---
        search = st.container(border=True)
        with search:
            s1, s2, s3, s4 = st.columns(4)

            with s1:
                material = st.selectbox("Select fence material", materials)
                fences = select_fences_by_material(material, consts)

            with s2:
                latches = cached_get_latches_per_material(material)
                caps = cached_get_caps_per_material(material)

                if fences:
                    fence = st.selectbox("Select fence type", fences)
                else:
                    st.selectbox("Select fence type", ["(no options)"], disabled=True)
                    fence = None

                if fence:
                    grades_df = cached_get_grades_by_fence(fence)
                    grades = grades_df["grade"].tolist() if grades_df is not None and not grades_df.empty else []
                else:
                    grades = []

            with s3:
                grade = st.selectbox("Select fence grade", grades if grades else ["(no options)"], disabled=(len(grades) == 0))
                if grade == "(no options)":
                    grade = None

            with s4:
                if grade and fence:
                    colors_df = cached_get_colors_by_fence_and_grade(fence, grade, material)
                    colors = colors_df["color"].tolist() if colors_df is not None and not colors_df.empty else []
                else:
                    colors = []
                color = st.selectbox("Select fence color", colors if colors else ["(no options)"], disabled=(len(colors) == 0))
                if color == "(no options)":
                    color = None

        if not (material and fence and grade and color):
            st.info("Select material, type, grade and color to see details.")
            return

        results_container = st.container(border=True)

        try:
            results = cached_get_fence_info_by_grade(fence, material, grade, color)
        except Exception as e:
            st.error(f"Error fetching fence info: {e}")
            return

        if results is None or results.empty:
            st.warning("No info found for the selected options.")
            return

        row0 = results.iloc[0]
        fence_img = row0.get("img", None)
        if fence_img is None or (isinstance(fence_img, float) and pd.isna(fence_img)) or not _is_valid_image_source(fence_img):
            fence_img = None

        with results_container:
            st.markdown(
                "<h2 style='color: rgba(130, 19, 2, 1.0);'>Selected Fence</h2>",
                unsafe_allow_html=True
            )

            col1, col2 = st.columns([0.45, 0.55])
            with col1:
                st.markdown(
                    """
                    <h3 style="color: rgba(130, 19, 2, 1.0);
                               border-bottom: 1px solid #ddd;
                               padding-bottom: 0.25em;">
                        Fence Info
                    </h3>
                    """,
                    unsafe_allow_html=True
                )

                st.markdown("<h4 style='color: rgba(130, 19, 2, 1.0);'>Name</h4>", unsafe_allow_html=True)
                st.markdown(f"<h5>{_fmt(color)} {_fmt(fence)}</h5>", unsafe_allow_html=True)

                st.markdown("<h4 style='color: rgba(130, 19, 2, 1.0);'>Available Heights</h4>", unsafe_allow_html=True)
                st.markdown(f"<h5>{_fmt(row0.get('heights'))}</h5>", unsafe_allow_html=True)

                st.markdown("<h4 style='color: rgba(130, 19, 2, 1.0);'>Available Widths</h4>", unsafe_allow_html=True)
                st.markdown(f"<h5>{_fmt(row0.get('widths'))}</h5>", unsafe_allow_html=True)

            with col2:
                _safe_show_image(fence_img, fallback=fence_img_fallback, fill=True)

            add_1, add_2 = st.columns(2)

            # ----------------- Latches -----------------
            with add_1:
                st.markdown(
                    "<h4 class='ctr' style='color: rgba(130, 19, 2, 1.0);'>Latches Options</h4>",
                    unsafe_allow_html=True
                )

                if not latches:
                    st.info("No latch options for this material.")
                else:
                    material_key = (material or "").replace(" ", "_").lower() or "default"
                    latch_idx_key = f"latch_idx_{material_key}"

                    total = len(latches)

                    # Init state
                    if latch_idx_key not in st.session_state:
                        st.session_state[latch_idx_key] = 0

                    # Reset index if material changed
                    if st.session_state.get("latch_material_key") != material_key:
                        st.session_state["latch_material_key"] = material_key
                        st.session_state[latch_idx_key] = 0

                    # --- NAVIGATION 
                    nav1, nav2, nav3 = st.columns([1, 1, 1])
                    with nav1:
                        prev_clicked = st.button(
                            "‹",
                            key=f"latch_prev_{material_key}",
                            use_container_width=True,
                            disabled=(total <= 1),
                        )
                    with nav3:
                        next_clicked = st.button(
                            "›",
                            key=f"latch_next_{material_key}",
                            use_container_width=True,
                            disabled=(total <= 1),
                        )

                    if prev_clicked:
                        st.session_state[latch_idx_key] = (st.session_state[latch_idx_key] - 1) % total
                    elif next_clicked:
                        st.session_state[latch_idx_key] = (st.session_state[latch_idx_key] + 1) % total

                    idx = st.session_state[latch_idx_key] % total
                    current = latches[idx] or {}

                    with nav2:
                        st.markdown(
                            f"<p style='text-align:center;margin:0'>{idx + 1} / {total}</p>",
                            unsafe_allow_html=True,
                        )

                    name = _fmt(current.get("name")).strip()
                    notes = _fmt(current.get("notes")).strip()
                    price_raw = _fmt(current.get("customer_price")).strip()
                    price_display = _format_price(price_raw)

                    col_name, col_price = st.columns(2)
                    with col_name:
                        st.markdown("<h5 class='ctr' style='color: rgba(130, 19, 2, 1.0);'>Name</h5>", unsafe_allow_html=True)
                        center_md(name or "—")
                    with col_price:
                        st.markdown("<h5 class='ctr' style='color: rgba(130, 19, 2, 1.0);'>Price</h5>", unsafe_allow_html=True)
                        if price_display:
                            center_md(f"<strong>{price_display}</strong>")

                    st.subheader("")  # spacing
                    img_center = st.columns([1, 2, 1])[1]
                    with img_center:
                        img_url = current.get("img")
                        # Wrap image in a div so CSS can control its max size
                        st.markdown("<div class='latch-cap-img-wrapper'>", unsafe_allow_html=True)
                        _safe_show_image(img_url, fallback=fence_img_fallback, fill=True)
                        st.markdown("</div>", unsafe_allow_html=True)


            # ----------------- Post Caps -----------------
            with add_2:
                st.markdown(
                    "<h4 class='ctr' style='color: rgba(130, 19, 2, 1.0);'>Post Caps Options</h4>",
                    unsafe_allow_html=True
                )

                if not caps:
                    st.info("No post caps options for this material.")
                else:
                    material_key = (material or "").replace(" ", "_").lower() or "default"
                    cap_idx_key = f"cap_idx_{material_key}"

                    total = len(caps)

                    # Init state
                    if cap_idx_key not in st.session_state:
                        st.session_state[cap_idx_key] = 0

                    # Reset index if material changed
                    if st.session_state.get("cap_material_key") != material_key:
                        st.session_state["cap_material_key"] = material_key
                        st.session_state[cap_idx_key] = 0

                    nav1, nav2, nav3 = st.columns([1, 1, 1])
                    with nav1:
                        prev_clicked = st.button(
                            "‹",
                            key=f"cap_prev_{material_key}",
                            use_container_width=True,
                            disabled=(total <= 1),
                        )
                    with nav3:
                        next_clicked = st.button(
                            "›",
                            key=f"cap_next_{material_key}",
                            use_container_width=True,
                            disabled=(total <= 1),
                        )

                    if prev_clicked:
                        st.session_state[cap_idx_key] = (st.session_state[cap_idx_key] - 1) % total
                    elif next_clicked:
                        st.session_state[cap_idx_key] = (st.session_state[cap_idx_key] + 1) % total

                    idx = st.session_state[cap_idx_key] % total
                    current = caps[idx] or {}

                    with nav2:
                        st.markdown(
                            f"<p style='text-align:center;margin:0'>{idx + 1} / {total}</p>",
                            unsafe_allow_html=True,
                        )

                    name = _fmt(current.get("name")).strip()
                    price_raw = _fmt(current.get("customer_price")).strip()
                    price_display = _format_price(price_raw)

                    col_name, col_price = st.columns(2)
                    with col_name:
                        st.markdown("<h5 class='ctr' style='color: rgba(130, 19, 2, 1.0);'>Name</h5>", unsafe_allow_html=True)
                        center_md(name or "—")
                    with col_price:
                        st.markdown("<h5 class='ctr' style='color: rgba(130, 19, 2, 1.0);'>Price</h5>", unsafe_allow_html=True)
                        if price_display:
                            center_md(f"<strong>{price_display}</strong>")

                    st.subheader("")
                    img_center = st.columns([1, 2, 1])[1]
                    with img_center:
                        img_url = current.get("img")
                        st.markdown("<div class='latch-cap-img-wrapper'>", unsafe_allow_html=True)
                        _safe_show_image(img_url, fallback=fence_img_fallback, fill=True)
                        st.markdown("</div>", unsafe_allow_html=True)
