import streamlit as st
import pickle
import pandas as pd
import requests

# --- KONFIGURASI HALAMAN ---
st.set_page_config(page_title="Sistem Rekomendasi Film", layout="wide")

# --- API KEY ---
TMDB_API_KEY = "4359622a966ba5b04ead2088a11c9e4b"

# --- LOAD MODEL ---
@st.cache_data
def load_model():
    try:
        with open('recommender_model.pkl', 'rb') as file:
            data = pickle.load(file)
        return data
    except FileNotFoundError:
        return None

model_data = load_model()

if model_data:
    movies = model_data['movies']
    cosine_sim = model_data['cosine_sim']
    indices = model_data['indices']
else:
    st.error("Model 'recommender_model.pkl' tidak ditemukan! Harap upload file model.")
    st.stop()

# --- FUNGSI BANTUAN ---
def format_list(data_list):
    return ", ".join(data_list) if data_list else "-"

def truncate_text(text, max_length=200):
    """Memotong teks agar tidak terlalu panjang di kartu."""
    text = str(text)
    if len(text) > max_length:
        return text[:max_length] + "..."
    return text

def fetch_movie_details_complete(movie_title):
    """Mengambil detail lengkap film dari TMDB API."""
    try:
        # 1. Search ID Film
        search_url = f"https://api.themoviedb.org/3/search/movie?api_key={TMDB_API_KEY}&query={movie_title}"
        search_res = requests.get(search_url, timeout=5).json()
        
        if search_res['results']:
            movie_data = search_res['results'][0]
            movie_id = movie_data['id']
            
            # 2. Ambil Detail
            details_url = f"https://api.themoviedb.org/3/movie/{movie_id}?api_key={TMDB_API_KEY}&append_to_response=credits,watch/providers"
            details = requests.get(details_url, timeout=5).json()
            
            poster_path = details.get('poster_path')
            full_poster = f"https://image.tmdb.org/t/p/w500/{poster_path}" if poster_path else "https://via.placeholder.com/500x750?text=No+Image"
            overview = details.get('overview', 'Sinopsis tidak tersedia.')
            year = details.get('release_date', '')[:4]
            rating = round(details.get('vote_average', 0), 1)
            
            # Ambil 3 Cast Teratas
            cast = [actor['name'] for actor in details['credits']['cast'][:3]]
            
            # Ambil Streaming Provider (Region ID)
            providers = []
            if 'results' in details['watch/providers'] and 'ID' in details['watch/providers']['results']:
                id_providers = details['watch/providers']['results']['ID']
                if 'flatrate' in id_providers:
                    for p in id_providers['flatrate']:
                        providers.append(p['provider_name'])

            # Ambil Sutradara
            director = "-"
            if 'credits' in details and 'crew' in details['credits']:
                directors = [x['name'] for x in details['credits']['crew'] if x['job'] == 'Director']
                if directors:
                    director = directors[0]
            
            return {
                "poster": full_poster,
                "title": details.get('title'),
                "overview": overview,
                "year": year,
                "rating": rating,
                "director": director,
                "cast": cast,
                "providers": providers
            }
    except Exception as e:
        print(f"Error fetching details: {e}")
        pass
    return None

def dapatkan_rekomendasi(title):
    """Mendapatkan list judul rekomendasi berdasarkan cosine similarity."""
    if title not in indices:
        return []
    idx = indices[title]
    if isinstance(idx, pd.Series):
        idx = idx.iloc[0]
    sim_scores = list(enumerate(cosine_sim[idx]))
    sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
    sim_scores = sim_scores[1:6]
    movie_indices = [i[0] for i in sim_scores]
    return movies['title'].iloc[movie_indices].tolist()

# --- SIDEBAR NAVIGASI ---
with st.sidebar:
    st.header("Navigasi")
    pilihan_menu = st.radio(
        "Pilih Halaman:", 
        ["🎥 Rekomendasi Film", "📂 Database Film"]
    )

# ==========================================
# HALAMAN 1: REKOMENDASI FILM
# ==========================================
if pilihan_menu == "🎥 Rekomendasi Film":
    st.title('🎬 Rekomendasi Film')
    st.caption('Sistem Rekomendasi Film dengan Metode Content Based Filtering.')
    st.write("Cari film favorit Anda untuk mendapatkan rekomendasi yang mirip.")

    movie_list = movies['title'].values
    selected_movie = st.selectbox(
        "Cari Film:", 
        movie_list, 
        index=None, 
        placeholder="Ketik judul film..."
    )

    if selected_movie:
        if st.button('🔍 Analisis & Rekomendasi', type="primary"):
            
            # --- A. FILM UTAMA ---
            info_utama = fetch_movie_details_complete(selected_movie)
            if info_utama:
                st.write("---")
                st.subheader("Film Pilihan Anda")
                c1, c2 = st.columns([1, 3])
                with c1:
                    st.image(info_utama['poster'], use_container_width=True)
                with c2:
                    st.markdown(f"## {info_utama['title']} ({info_utama['year']})")
                    st.markdown(f"⭐ **{info_utama['rating']}** | 🎬 **{info_utama['director']}**")
                    st.markdown(f"🎭 **Cast:** {format_list(info_utama['cast'])}")
                    
                    if info_utama['providers']:
                        st.success(f"📺 Tayang di: {format_list(info_utama['providers'])}")
                    
                    st.info(info_utama['overview'])
            
            # --- B. REKOMENDASI ---
            st.write("---")
            st.subheader(f"Rekomendasi Serupa:")
            
            with st.spinner('Sedang menyusun rekomendasi...'):
                recommendations = dapatkan_rekomendasi(selected_movie)
                
                if recommendations:
                    cols = st.columns(2) 
                    
                    for i, rec_title in enumerate(recommendations):
                        col_idx = i % 2
                        info = fetch_movie_details_complete(rec_title)
                        
                        if info:
                            with cols[col_idx]:
                                with st.container(border=True):
                                    col_img, col_text = st.columns([1, 2.5]) 
                                    
                                    with col_img:
                                        st.image(info['poster'], use_container_width=True)
                                    
                                    with col_text:
                                        st.markdown(f"##### {info['title']}")
                                        st.caption(f"📅 {info['year']} | ⭐ {info['rating']}")
                                        st.caption(f"🎬 Sutradara: {info['director']}")
                                        
                                        if info['providers']:
                                            prov_str = ", ".join(info['providers'][:2])
                                            st.markdown(f":green-background[{prov_str}]")
                                        
                                        overview_text = truncate_text(info['overview'], 150)
                                        st.write(overview_text) 
                                        
                                        if info['cast']:
                                             st.caption(f"*Cast: {info['cast'][0]}*")
                else:
                    st.warning("Tidak ada rekomendasi ditemukan.")

# ==========================================
# HALAMAN 2: DATABASE FILM 
# ==========================================
elif pilihan_menu == "📂 Database Film":
    st.title("📂 Database Film")
    st.caption("Daftar lengkap film dalam database setelah filtering.")
    st.caption(f"Total Film Tersedia: {len(movies)} judul")

    items_per_page = 12
    
    if 'db_page' not in st.session_state:
        st.session_state.db_page = 0

    start_idx = st.session_state.db_page * items_per_page
    end_idx = start_idx + items_per_page

    batch_movies = movies.iloc[start_idx:end_idx]

    if not batch_movies.empty:
        cols = st.columns(4)
        
        for i, (index, row) in enumerate(batch_movies.iterrows()):
            col_idx = i % 4
            
            with cols[col_idx]:
                poster_url = "https://via.placeholder.com/500x750?text=No+Image"
                try:
                    search_url = f"https://api.themoviedb.org/3/search/movie?api_key={TMDB_API_KEY}&query={row['title']}"
                    res = requests.get(search_url, timeout=2).json()
                    if res['results']:
                        path = res['results'][0].get('poster_path')
                        if path:
                            poster_url = f"https://image.tmdb.org/t/p/w300/{path}"
                except:
                    pass

                with st.container(border=True):
                    st.image(poster_url, use_container_width=True)
                    short_title = row['title'][:40] + "..." if len(row['title']) > 40 else row['title']
                    st.markdown(f"**{short_title}**")
                    st.caption(f"📅 {row.get('release_year', '-')}")
    else:
        st.info("Tidak ada data film lagi.")

    st.write("---")
    
    col_space_left, col_prev, col_page, col_next, col_space_right = st.columns([5, 1, 2, 1, 5])
    
    with col_prev:
        if st.button("⬅️", disabled=(st.session_state.db_page == 0), use_container_width=True, help="Halaman Sebelumnya"):
            st.session_state.db_page -= 1
            st.rerun()

    with col_page:
        total_pages = (len(movies) // items_per_page) + 1
        current_page = st.session_state.db_page + 1
        st.markdown(
            f"""
            <div style="text-align: center; padding-top: 10px; font-weight: bold;">
                Halaman {current_page} dari {total_pages}
            </div>
            """, 
            unsafe_allow_html=True
        )

    with col_next:
        if st.button("➡️", disabled=(end_idx >= len(movies)), use_container_width=True, help="Halaman Selanjutnya"):
            st.session_state.db_page += 1
            st.rerun()