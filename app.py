
import streamlit as st
import pandas as pd
import os
from datetime import datetime
import plotly.express as px

st.set_page_config(page_title="VPA F&O Scanner", layout="wide", page_icon="📈")

SHEET_ID = "1-HSQA3wZPEFNkAjWb-tIqnLE_PwPpT-iP4uS3e4be8w"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}"
HIST_PATH = "data/historical_base.csv"
FNO_PATH = "data/fno_list.csv"
SECTOR_PATH = "data/sector_map.csv"

st.title("📈 VPA F&O Scanner - Future & Option Stocks Only (227 Stocks) + Sector")
st.caption("Only F&O stocks | Sector Strength | Top per Sector | Best for Options Trading | Permanent GSheets")

@st.cache_data
def load_hist():
    try:
        from streamlit_gsheets import GSheetsConnection
        conn = st.connection("gsheets", type=GSheetsConnection)
        df = conn.read(spreadsheet=SHEET_URL, ttl=0)
        if len(df)>10:
            return df, conn
    except:
        pass
    if os.path.exists(HIST_PATH):
        return pd.read_csv(HIST_PATH, parse_dates=['DATE1'], dayfirst=True), None
    return pd.DataFrame(), None

@st.cache_data
def load_fno():
    if os.path.exists(FNO_PATH):
        df=pd.read_csv(FNO_PATH)
        return df
    return pd.DataFrame(columns=['SYMBOL','SECTOR'])

hist_df, gs_conn = load_hist()
fno_df = load_fno()
sector_dict = dict(zip(fno_df['SYMBOL'], fno_df['SECTOR'])) if len(fno_df)>0 else {}

def get_sector(sym):
    return sector_dict.get(sym, "OTHERS")

with st.sidebar:
    st.header("F&O Filters")
    sector_filter = st.multiselect("Sector Filter", sorted(fno_df['SECTOR'].unique().tolist()) if len(fno_df)>0 else ["BANK","IT","AUTO"], default=[])
    min_price = st.slider("Min Price", 0, 5000, 50)
    min_rr = st.slider("Min RR", 0.0, 3.0, 1.2)
    st.divider()
    st.write(f"F&O Universe: {len(fno_df)} stocks")
    st.write(f"Hist: {len(hist_df)} rows")
    st.markdown(f"[Sheet]({SHEET_URL})")

def compute(daily_df, hist_df):
    results=[]
    hist_group={}
    if len(hist_df)>0 and 'SYMBOL' in hist_df.columns:
        for sym,g in hist_df.groupby('SYMBOL'):
            g=g.sort_values('DATE1')
            hist_group[sym]={'vol20':g['TTL_TRD_QNTY'].tail(20).mean(),'high10':g['HIGH_PRICE'].tail(10).max(),'low10':g['LOW_PRICE'].tail(10).min()}
    for _, row in daily_df.iterrows():
        sym=str(row['SYMBOL']).strip().upper()
        if sym not in sector_dict: # only F&O
            continue
        try:
            close=float(row['CLOSE_PRICE']); open_p=float(row['OPEN_PRICE']); high=float(row['HIGH_PRICE']); low=float(row['LOW_PRICE']); vol=float(row['TTL_TRD_QNTY'])
        except: continue
        if close<10: continue
        h=hist_group.get(sym, {'vol20':vol,'high10':high,'low10':low})
        vol20=h['vol20']; prior_high10=h['high10']; prior_low10=h['low10']
        vol_vs=vol/vol20 if vol20>0 else 1
        spread=high-low; spread_pct=spread/close*100 if close>0 else 0; close_loc=(close-low)/spread if spread>0 else 0.5; body_pct=(close-open_p)/close*100 if close>0 else 0
        dist_high=(prior_high10-close)/close*100; near_high=abs(dist_high)<=3; breakout=close>prior_high10
        intra=0
        if spread_pct>2.5: intra+=30
        if close_loc>0.65: intra+=15
        if 1.2<=vol_vs<=2.0: intra+=25
        if breakout and close_loc>0.6: intra+=20
        if spread_pct<1.5 and near_high and vol_vs>1.5: intra-=30
        if vol_vs>2.5: intra-=20
        if body_pct>0: intra+=10
        swing=0
        if spread_pct>2.5 and close_loc>0.65 and 1.2<=vol_vs<=1.8: swing+=40
        if breakout and close_loc>0.65 and 1.2<=vol_vs<=2.0: swing+=30
        if near_high and spread_pct>2.5 and close_loc>0.6: swing+=15
        if spread_pct<1.5 and near_high: swing-=40
        if vol_vs>2.5: swing-=30
        if near_high and vol_vs<0.9 and spread_pct>0.5: retest="LowVol Retest"; sig="YES - BUY Retest" if close_loc>0.6 else "WAIT"
        elif near_high and 0.9<=vol_vs<=1.3: retest="Healthy Retest"; sig="YES - BUY Retest" if close_loc>0.5 and body_pct>0 else "WAIT"
        elif near_high and vol_vs>1.5 and spread_pct<1.5: retest="Failed Retest - Absorption"; sig="NO - Avoid"
        elif breakout: retest="Breakout Day"; sig="YES - Momentum" if intra>=50 else "NO"
        else: retest=""; sig=""
        sl_intra=round(low*0.998,2); tgt1=round(close+spread*1.0,2); tgt2=round(close+spread*1.8,2); rr=(tgt1-close)/(close-sl_intra) if (close-sl_intra)>0 else 0
        sl_swing=round(min(low*0.97, prior_low10*0.99),2); tgt_swing=round(close+spread*2.5,2)
        intra_mom="YES" if intra>=50 else "NO"; swing_mom="YES" if swing>=40 else "NO"
        if intra_mom=="YES" and swing_mom=="YES": action="BOTH BEST - FUT+OPT BUY"
        elif sig=="YES - BUY Retest": action="SWING BUY - CE BUY"
        elif intra_mom=="YES": action="Intraday Long - CE Scalp"
        elif swing_mom=="YES": action="Swing Long - CE Positional"
        else: action="Avoid" if retest=="Failed Retest - Absorption" else "No Trade"
        sector=get_sector(sym)
        results.append([sym, sector, close, round(vol_vs,2), round(spread_pct,2), round(close_loc,2), round(dist_high,2), breakout, intra, swing, intra_mom, swing_mom, retest, sig, sl_intra, tgt1, tgt2, round(rr,2), sl_swing, tgt_swing, action, vol])
    cols=["SYMBOL","SECTOR","CLOSE","Vol_vs_20SMA","Spread_%","Close_Loc","Dist_High%","Breakout","INTRADAY_SCORE","SWING_SCORE","INTRADAY_MOM","SWING_MOM","Retest_Type","Retest_Signal","SL_Intraday","TGT1","TGT2","RR","SL_Swing","TGT_Swing","Action","VOL"]
    return pd.DataFrame(results, columns=cols)

st.subheader("1️⃣ Upload Full NSE Bhavcopy - App auto filters only F&O stocks")
uploaded=st.file_uploader("Upload bhavcopy CSV", type=['csv','xlsx'])
if uploaded:
    if uploaded.name.endswith('.csv'): daily=pd.read_csv(uploaded)
    else: daily=pd.read_excel(uploaded)
    daily.columns=[c.strip().upper() for c in daily.columns]
    for k in list(daily.columns):
        if 'TRD' in k and 'QTY' in k:
            daily['TTL_TRD_QNTY']=daily[k]
    for k,v in {'CLOSE':'CLOSE_PRICE','LAST':'CLOSE_PRICE','OPEN':'OPEN_PRICE','HIGH':'HIGH_PRICE','LOW':'LOW_PRICE','VOLUME':'TTL_TRD_QNTY','TOTTRDQTY':'TTL_TRD_QNTY'}.items():
        if k in daily.columns and v not in daily.columns:
            daily[v]=daily[k]
    daily=daily.dropna(subset=['SYMBOL'])
    signals=compute(daily, hist_df)
    if sector_filter:
        signals=signals[signals['SECTOR'].isin(sector_filter)]
    signals=signals[signals['CLOSE']>=min_price]
    signals=signals[signals['RR']>=min_rr]

    st.success(f"Total bhavcopy {len(daily)} | F&O filtered {len(signals)} | F&O Universe {len(fno_df)}")

    # Sector Strength
    st.subheader("📊 Sector Momentum - Which sector will move tomorrow? (F&O only)")
    sector_stats=signals.groupby('SECTOR').agg(avg_score=('INTRADAY_SCORE','mean'), count_mom=('INTRADAY_MOM', lambda x: (x=='YES').sum()), avg_vol=('Vol_vs_20SMA','mean'), count=('SYMBOL','count')).reset_index().sort_values('avg_score', ascending=False)
    col1,col2=st.columns(2)
    with col1:
        st.dataframe(sector_stats, use_container_width=True)
    with col2:
        fig_sec=px.bar(sector_stats, x='SECTOR', y='avg_score', color='avg_score', color_continuous_scale='RdYlGn', title='Sector Avg Score - Stronger Tomorrow', text='count_mom')
        st.plotly_chart(fig_sec, use_container_width=True)

    st.subheader("2️⃣ Stocks in Particular Sector (F&O)")
    if len(signals)>0:
        selected_sector=st.selectbox("Select Sector", sorted(signals['SECTOR'].unique().tolist()))
        sector_stocks=signals[signals['SECTOR']==selected_sector].sort_values('INTRADAY_SCORE', ascending=False)
        st.write(f"Top momentum in {selected_sector} - F&O stocks only")
        st.dataframe(sector_stocks, use_container_width=True, height=400)
        st.download_button(f"Download {selected_sector} F&O CSV", sector_stocks.to_csv(index=False).encode(), f"{selected_sector}_FNO.csv")

    st.subheader("🔥 Top 20 F&O Momentum for Tomorrow")
    tab1,tab2,tab3,tab4=st.tabs(["BOTH BEST","Intraday CE Scalp","Swing CE","Avoid"])
    with tab1:
        both=signals[(signals['INTRADAY_MOM']=="YES") & (signals['SWING_MOM']=="YES")].sort_values('INTRADAY_SCORE', ascending=False).head(20)
        st.dataframe(both, use_container_width=True)
        st.download_button("Download BOTH BEST F&O", both.to_csv(index=False).encode(), "fno_both_best.csv")
    with tab2:
        intra=signals[signals['INTRADAY_MOM']=="YES"].sort_values('INTRADAY_SCORE', ascending=False).head(20)
        st.dataframe(intra, use_container_width=True)
    with tab3:
        retest=signals[signals['Retest_Signal'].str.contains("BUY Retest", na=False)].sort_values('INTRADAY_SCORE', ascending=False).head(20)
        st.dataframe(retest, use_container_width=True)
    with tab4:
        avoid=signals[signals['Retest_Type']=="Failed Retest - Absorption"].sort_values('Vol_vs_20SMA', ascending=False).head(20)
        st.dataframe(avoid, use_container_width=True)

    st.subheader("All F&O Signals")
    st.dataframe(signals.sort_values('INTRADAY_SCORE', ascending=False), use_container_width=True, height=500)
    st.download_button("Download All F&O Signals", signals.to_csv(index=False).encode(), "fno_all.csv")

    fig=px.scatter(signals, x="Vol_vs_20SMA", y="Spread_%", color="SECTOR", size="INTRADAY_SCORE", hover_data=["SYMBOL","Action"], title="F&O Sector wise Effort vs Result")
    st.plotly_chart(fig, use_container_width=True)

    if st.checkbox("Auto-store to Google Sheets", value=True):
        save_df=daily[daily['SYMBOL'].astype(str).str.upper().isin(fno_df['SYMBOL'].tolist())].copy()
        if 'DATE1' not in save_df.columns:
            save_df['DATE1']=datetime.now().strftime('%d-%b-%Y')
        cols=['SYMBOL','DATE1','OPEN_PRICE','HIGH_PRICE','LOW_PRICE','CLOSE_PRICE','TTL_TRD_QNTY']
        save_df=save_df[[c for c in cols if c in save_df.columns]]
        try:
            from streamlit_gsheets import GSheetsConnection
            conn=st.connection("gsheets", type=GSheetsConnection)
            existing=conn.read(spreadsheet=SHEET_URL, ttl=0)
            combined=pd.concat([existing, save_df], ignore_index=True).drop_duplicates(subset=['SYMBOL','DATE1'], keep='last')
            conn.update(spreadsheet=SHEET_URL, data=combined)
            st.success(f"Stored F&O {len(save_df)} to GSheets Total {len(combined)}")
        except Exception as e:
            st.info(f"Local save. Error {e}")
            combined=pd.concat([hist_df, save_df], ignore_index=True) if len(hist_df)>0 else save_df
            combined.to_csv(HIST_PATH, index=False)
else:
    st.info("Upload full NSE bhavcopy - App will filter only 227 F&O stocks automatically")
    st.write(f"F&O List Preview ({len(fno_df)} stocks)")
    st.dataframe(fno_df, use_container_width=True, height=300)
