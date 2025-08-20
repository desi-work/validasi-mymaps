import streamlit as st
import pandas as pd
from rapidfuzz import fuzz, process
import csv

# ==========================
# Fungsi baca CSV fleksibel
# ==========================
def read_csv_flexible(file):
    try:
        # Baca sample untuk sniff delimiter
        sample = file.read(2048).decode("utf-8", errors="ignore")
        file.seek(0)

        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=";,|\t")
            delimiter = dialect.delimiter
        except Exception:
            delimiter = ";"  # fallback default

        # Coba baca pakai delimiter
        try:
            df = pd.read_csv(file, sep=delimiter, encoding="utf-8")
        except Exception:
            file.seek(0)
            try:
                df = pd.read_csv(file, sep=delimiter, encoding="latin1")
            except Exception:
                file.seek(0)
                try:
                    df = pd.read_csv(file, sep=";", encoding="utf-8")
                except Exception:
                    file.seek(0)
                    try:
                        df = pd.read_csv(file, sep=",", encoding="utf-8")
                    except Exception:
                        # kalau semua gagal → buat DataFrame kosong
                        df = pd.DataFrame(columns=["Lokasi", "Lat", "Long"])

        # Rapikan nama kolom
        df.columns = [c.strip() for c in df.columns]
        return df

    except Exception:
        return pd.DataFrame(columns=["Lokasi", "Lat", "Long"])

# ==========================
# Normalisasi teks
# ==========================
def normalize_text(text):
    if pd.isna(text):
        return ""
    return str(text).strip().lower()

# ==========================
# Aplikasi Streamlit
# ==========================
st.title("🔎 Validasi Data MyMaps vs Web Database")

maps_file = st.file_uploader("📂 Upload file MyMaps (CSV)", type=["csv"])
db_file = st.file_uploader("📂 Upload file Web Database (CSV)", type=["csv"])

if maps_file and db_file:
    try:
        maps = read_csv_flexible(maps_file)
        db = read_csv_flexible(db_file)

        if maps.empty:
            st.error("⚠️ File MyMaps kosong atau tidak terbaca!")
            st.stop()
        if db.empty:
            st.error("⚠️ File Web Database kosong atau tidak terbaca!")
            st.stop()

        st.success("✅ File berhasil dibaca!")

        st.subheader("📋 Preview MyMaps")
        st.dataframe(maps.head())
        st.subheader("📋 Preview Web Database")
        st.dataframe(db.head())

        # Pastikan kolom wajib ada
        required_cols = ["Lokasi", "Lat", "Long"]
        for col in required_cols:
            if col not in maps.columns:
                st.error(f"Kolom '{col}' tidak ditemukan di MyMaps!")
                st.stop()
            if col not in db.columns:
                st.error(f"Kolom '{col}' tidak ditemukan di Web Database!")
                st.stop()

        # Konversi Lat/Long ke float (jaga-jaga kalau ada string)
        maps["Lat"] = pd.to_numeric(maps["Lat"], errors="coerce")
        maps["Long"] = pd.to_numeric(maps["Long"], errors="coerce")
        db["Lat"] = pd.to_numeric(db["Lat"], errors="coerce")
        db["Long"] = pd.to_numeric(db["Long"], errors="coerce")

        # Normalisasi lokasi
        maps["lokasi_norm"] = maps["Lokasi"].apply(normalize_text)
        db["lokasi_norm"] = db["Lokasi"].apply(normalize_text)

        belum_masuk = []

        # Cek data MyMaps vs Database
        for _, row in maps.iterrows():
            lokasi_gm = row["lokasi_norm"]
            lat_gm = row["Lat"]
            long_gm = row["Long"]

            best_match = process.extractOne(
                lokasi_gm, db["lokasi_norm"], scorer=fuzz.token_sort_ratio
            )

            if best_match:
                match_name, score, idx = best_match
                if score >= 85:
                    continue  # sudah ada

            belum_masuk.append({
                "Lokasi": row["Lokasi"],
                "Lat": float(lat_gm) if pd.notna(lat_gm) else None,
                "Long": float(long_gm) if pd.notna(long_gm) else None
            })

        # ==========================
        # Output hasil validasi
        # ==========================
        if belum_masuk:
            st.warning("⚠️ Ada data di MyMaps yang belum ada di Web Database")
            hasil_df = pd.DataFrame(belum_masuk)
            st.dataframe(hasil_df)

            csv_data = hasil_df.to_csv(index=False, float_format="%.6f")
            st.download_button(
                label="💾 Download Hasil Validasi",
                data=csv_data,
                file_name="hasil_validasi.csv",
                mime="text/csv"
            )
        else:
            st.success("🎉 Semua data MyMaps sudah ada di Web Database!")

    except Exception as e:
        st.error(f"Terjadi error internal: {e}")
