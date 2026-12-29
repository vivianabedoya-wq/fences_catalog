import json
import pandas as pd
from .supabase_client import supabase

FENCES_TABLE = "Catalog_Fences"
GRADES_TABLE = "Catalog_Grades"

def get_fence_info_by_grade(fence: str, material: str, grade: str, color: str) -> pd.DataFrame:

    grade_resp = (
        supabase.table("Catalog_Grades")
        .select("id")
        .eq("grade", grade)
        .eq("material", material)
        .limit(1)
        .execute()
    )

    if not grade_resp.data:
        grade_resp = (
            supabase.table("Catalog_Grades")
            .select("id")
            .ilike("grade", grade)
            .ilike("material", material)
            .limit(1)
            .execute()
        )

    if not grade_resp.data:
        raise ValueError(f"Grade '{grade}' for material '{material}' was not found")

    id_grade = grade_resp.data[0]["id"]

    fences_resp = (
        supabase.table("Catalog_Fences")
        .select("*, Catalog_Grades(grade)")
        .eq("name", fence)
        .eq("material", material)   # opcional si ya confías en id_grade
        .eq("id_grade", id_grade)
        .eq("color", color)
        .limit(1)
        .execute()
    )

    if not fences_resp.data:
        return pd.DataFrame()

    df = pd.DataFrame(fences_resp.data)

    if "Catalog_Grades" in df.columns:
        df["grade"] = df["Catalog_Grades"].apply(lambda g: g.get("grade") if g else None)
        df.drop(columns=["Catalog_Grades"], inplace=True)

    return df


def get_grades_by_fence(fence_name: str) -> pd.DataFrame:

    response = supabase.table("Catalog_Fences") \
        .select("id_grade, material, Catalog_Grades(grade)") \
        .eq("name", fence_name) \
        .execute()

    if not response.data:
        return pd.DataFrame()

    df = pd.DataFrame(response.data)

    if "Catalog_Grades" in df.columns:
        df["grade"] = df["Catalog_Grades"].apply(lambda g: g.get("grade") if g else None)
        df.drop(columns=["Catalog_Grades"], inplace=True)

    df = df.drop_duplicates(subset=["id_grade", "material", "grade"])

    return df

def get_colors_by_fence_and_grade(fence: str, grade_name: str, material: str) -> pd.DataFrame:
    grade_resp = (
        supabase.table("Catalog_Grades")
        .select("id")
        .eq("grade", grade_name)
        .eq("material", material)
        .limit(1)
        .execute()
    )

    if not grade_resp.data:
        grade_resp = (
            supabase.table("Catalog_Grades")
            .select("id")
            .ilike("grade", grade_name)
            .ilike("material", material)
            .limit(1)
            .execute()
        )

    if not grade_resp.data:
        raise ValueError(f"Grade '{grade_name}' for material '{material}' was not found")

    id_grade = grade_resp.data[0]["id"]

    fences_resp = (
        supabase.table("Catalog_Fences")
        .select("color")
        .eq("name", fence)
        .eq("id_grade", id_grade)
        .execute()
    )

    if not fences_resp.data:
        return pd.DataFrame(columns=["color"])

    df = pd.DataFrame(fences_resp.data).drop_duplicates(subset=["color"])
    return df


def get_latches_per_material(material: str) -> pd.DataFrame:

    json_value = json.dumps([material])

    latches_resp = supabase.table("Catalog_Latches") \
        .select("name, notes, img, customer_price") \
        .filter("available", "cs", json_value) \
        .execute()

    return pd.DataFrame(latches_resp.data)

def get_caps_per_material(material: str) -> pd.DataFrame:

    caps_resp = supabase.table("Catalog_Caps") \
        .select("name, price, img") \
        .filter("material", "eq", material) \
        .execute()

    return pd.DataFrame(caps_resp.data)


