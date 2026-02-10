import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np

# ---------------------------------------------------------
# アプリ設定
# ---------------------------------------------------------
st.set_page_config(page_title="ライフプラン・シミュレーター (Pro)", layout="wide")

st.title('💰 人生設計シミュレーター Pro')
st.markdown("""
インフレ・金利変動を考慮した精密診断に加え、「破産回避のための具体的な対策」 を自動提案します。
""")

# ---------------------------------------------------------
# サイドバー：詳細設定
# ---------------------------------------------------------
st.sidebar.header("⚙️ シナリオ設定")

# 1. 経済・市況
with st.sidebar.expander("📈 経済・インフレ設定", expanded=True):
    inflation_rate = st.sidebar.slider("物価上昇率 (年/%)", 0.0, 5.0, 2.0, 0.1) / 100
    income_growth = st.sidebar.slider("給与上昇率 (年/%)", -1.0, 5.0, 1.0, 0.1) / 100
    asset_yield = st.sidebar.slider("資産運用利回り (年/%)", 0.0, 10.0, 4.0, 0.1) / 100

# 2. 基本プロフィール
with st.sidebar.expander("👤 基本情報", expanded=True):
    current_age = st.number_input("現在の年齢", 20, 70, 35)
    retire_age = st.number_input("引退年齢", 50, 80, 65)
    life_expectancy = st.number_input("想定寿命", 70, 100, 95)
    current_asset = st.number_input("現在の貯蓄額 (万円)", 0, 50000, 500, step=50)

# 3. 収支 (現在価値)
with st.sidebar.expander("💴 収入・支出 (現在の価値)", expanded=False):
    st.markdown("**現役時代**")
    monthly_income_work = st.number_input("月手取り給与 (万円)", 10, 300, 35)
    bonus_yearly = st.number_input("年間ボーナス手取り (万円)", 0, 2000, 100)
    monthly_expense_work = st.number_input("月基本生活費 (住居費除) (万円)", 5, 300, 18)
    yearly_expense_special = st.number_input("年間特別費 (旅行等) (万円)", 0, 500, 40)
    
    st.markdown("**老後**")
    monthly_pension = st.number_input("老後の月年金収入 (万円)", 0, 300, 16)
    monthly_expense_retire = st.number_input("老後の月基本生活費 (住居費除) (万円)", 5, 300, 15)

# 4. 住宅プラン
with st.sidebar.expander("🏠 住居費プラン", expanded=False):
    housing_type = st.radio("住まいの予定", ["住宅を購入する", "賃貸に住み続ける"])
    buy_house = (housing_type == "住宅を購入する")
    
    if buy_house:
        house_price = st.number_input("物件価格 (万円)", 1000, 30000, 4500, step=100)
        down_payment = st.number_input("頭金 (万円)", 0, house_price, 500, step=50)
        loan_years = st.number_input("ローン期間 (年)", 1, 35, 35)
        interest_rate = st.number_input("住宅ローン金利 (%)", 0.1, 5.0, 1.5, step=0.1) / 100
        monthly_maintenance = st.number_input("購入後の月維持費 (万円)", 0, 20, 3, step=1)
    else:
        current_rent = st.number_input("現在の家賃 (万円)", 0, 100, 12, step=1)

# 5. 車両プラン
with st.sidebar.expander("🚗 車両プラン", expanded=False):
    buy_car = st.checkbox("車を買い替える", value=True)
    if buy_car:
        car_price = st.number_input("車の価格 (万円)", 50, 1500, 350, step=10)
        car_interval = st.number_input("買い替えサイクル (年)", 3, 20, 8)
        car_end_age = st.number_input("車を手放す年齢", 60, 90, 75)
    else:
        car_price = 0; car_interval = 100; car_end_age = 0

# ---------------------------------------------------------
# ロジック計算
# ---------------------------------------------------------
def calculate_loan_payment(principal, rate, years):
    if principal <= 0 or years <= 0: return 0
    if rate == 0: return principal / years * 10000 / 12
    r = rate / 12; n = years * 12
    return principal * 10000 * r * (1 + r)**n / ((1 + r)**n - 1)

def run_simulation(improvement_monthly=0):
    ages, assets_nom, assets_real = [], [], []
    incomes, expenses, events = [], [], []
    
    current_money = current_asset * 10000
    current_annual_income = (monthly_income_work * 12 + bonus_yearly) * 10000
    
    # 改善額(月額万円)を年額円に換算して収入に加算(または支出削減)
    improvement_yearly = improvement_monthly * 12 * 10000

    loan_payment_monthly = 0; loan_end_age = 0
    if buy_house:
        loan_end_age = current_age + loan_years
        loan_principal = house_price - down_payment
        if loan_principal > 0:
            loan_payment_monthly = calculate_loan_payment(loan_principal, interest_rate, loan_years)
            current_money -= down_payment * 10000

    for i, age in enumerate(range(current_age, life_expectancy + 1)):
        ages.append(age)
        event_msg = ""
        inflation_factor = (1 + inflation_rate) ** i
        
        # 1. 収入
        if age < retire_age:
            income = current_annual_income + improvement_yearly # 改善効果
            current_annual_income *= (1 + income_growth)
        else:
            income = monthly_pension * 12 * 10000
            # 引退後も改善効果(節約)は続くと仮定
            income += improvement_yearly 
            if age == retire_age: event_msg += "🍵引退 "
        
        incomes.append(income / 10000)

        # 2. 支出
        if age < retire_age:
            base_expense = (monthly_expense_work * 12 + yearly_expense_special) * 10000
        else:
            base_expense = (monthly_expense_retire * 12) * 10000
        
        base_expense *= inflation_factor
        
        # 住居費
        housing_cost = 0
        if buy_house:
            if age == current_age: event_msg += "🏠購入 "
            if age < loan_end_age:
                housing_cost += loan_payment_monthly * 12
                if age == loan_end_age - 1: event_msg += "🎉完済 "
            housing_cost += (monthly_maintenance * 12 * 10000) * inflation_factor
        else:
            housing_cost += (current_rent * 12 * 10000) * inflation_factor

        # 車
        car_cost = 0
        if buy_car and age <= car_end_age:
            if (age - current_age) > 0 and (age - current_age) % car_interval == 0:
                car_cost = (car_price * 10000) * inflation_factor
                event_msg += "🚗買替 "
            if age == car_end_age: event_msg += "🚏返納 "

        total_expense = base_expense + housing_cost + car_cost
        expenses.append(total_expense / 10000)
        events.append(event_msg)

        # 資産増減
        balance = income - total_expense
        investment_profit = current_money * asset_yield if current_money > 0 else 0
        current_money += (balance + investment_profit)
        
        assets_nom.append(current_money / 10000)
        assets_real.append((current_money / 10000) / inflation_factor)

    return pd.DataFrame({
        "年齢": ages, "名目資産": assets_nom, "実質資産": assets_real,
        "収入": incomes, "支出": expenses, "イベント": events
    })

# ---------------------------------------------------------
# メイン画面表示
# ---------------------------------------------------------
df_result = run_simulation()
min_asset = df_result['名目資産'].min()
final_asset_real = df_result.iloc[-1]['実質資産']

# --- コンサル判定ロジック ---
if min_asset < 0:
    crash_age = df_result[df_result['名目資産'] < 0].iloc[0]['年齢']
    life_left = crash_age - current_age
    status = "🚨 破綻の危機"
    color = "red"
    main_msg = f"**{crash_age}歳（あと{life_left}年）** で資金が底をつきます。"
    
    # 逆算シミュレーション: いくら改善すればいいか探索
    needed_improvement = 0
    for try_val in range(1, 200): # 1万〜200万まで探索
        df_try = run_simulation(improvement_monthly=try_val)
        if df_try['名目資産'].min() >= 0:
            needed_improvement = try_val
            break
            
elif final_asset_real < 0:
    status = "⚠️ インフレ負け"
    color = "orange"
    main_msg = "額面は黒字ですが、インフレにより実質的な購買力はマイナスです。"
    needed_improvement = 0 # 簡易化のため
else:
    status = "✅ 安全圏"
    color = "green"
    main_msg = "インフレを考慮しても、資産を維持できる素晴らしい計画です。"
    needed_improvement = 0

# --- ダッシュボード ---
st.subheader("📊 診断サマリー")
c1, c2, c3 = st.columns(3)
c1.metric("判定結果", status, delta_color="off")
c2.metric("資金寿命", f"{crash_age}歳まで" if min_asset < 0 else "100歳以上OK")
c3.metric("最低資産額", f"{int(min_asset):,} 万円", delta="ショート" if min_asset < 0 else "余裕", delta_color="normal")

st.markdown(f"### {main_msg}")

# --- 【ここが価値】解決策の提示 ---
if min_asset < 0:
    st.error(f"""
    ### 💡 あなたへの処方箋
    このままでは **{crash_age}歳** で破綻します。回避するには、以下の **いずれか** の対策が必要です。
    
    1.  **毎月の収支改善**: 月に **あと {needed_improvement} 万円**、収入を増やすか支出を減らす。
    2.  **長く働く**: 引退年齢（{retire_age}歳）を遅らせる。
    3.  **目標を下げる**: 住宅予算や車のランクを下げる。
    
    「月{needed_improvement}万なら通信費と保険の見直しでいけるかも？」など、具体的に考えてみましょう。
    """)
    
    # 改善後のグラフ（点線）を表示するためのデータ作成
    if needed_improvement > 0:
        df_fixed = run_simulation(improvement_monthly=needed_improvement)
        st.caption(f"※下のグラフの緑点線は、月{needed_improvement}万円改善した場合の未来です。")

# --- グラフ表示 ---
tab1, tab2, tab3 = st.tabs(["📉 資産推移", "📑 未来の家計簿", "🛡️ 保障額チェック"])

with tab1:
    fig = go.Figure()
    # 現状（名目）
    fig.add_trace(go.Scatter(x=df_result['年齢'], y=df_result['名目資産'], mode='lines', name='現状(額面)', line=dict(color=color, width=3)))
    # 現状（実質）
    fig.add_trace(go.Scatter(x=df_result['年齢'], y=df_result['実質資産'], mode='lines', name='現状(実質価値)', line=dict(color='gray', width=1, dash='dot')))
    
    # 改善プラン（ある場合のみ）
    if min_asset < 0 and needed_improvement > 0:
        fig.add_trace(go.Scatter(
            x=df_fixed['年齢'], y=df_fixed['名目資産'], 
            mode='lines', name=f'改善プラン(+{needed_improvement}万/月)', 
            line=dict(color='green', width=2, dash='dashdot')
        ))

    # イベントマーカー
    events = df_result[df_result['イベント'] != ""]
    if not events.empty:
        fig.add_trace(go.Scatter(x=events['年齢'], y=events['名目資産'], mode='markers', marker=dict(size=8, color='blue'), name='イベント'))

    fig.add_hline(y=0, line_color="red", line_width=1)
    
    # --- 【修正箇所】グラフ固定化の設定 ---
    fig.update_layout(
        height=400, 
        margin=dict(l=20, r=20, t=30, b=20),
        xaxis=dict(fixedrange=True), # X軸のズーム・移動固定
        yaxis=dict(fixedrange=True), # Y軸のズーム・移動固定
        dragmode=False,              # ドラッグ操作無効化
    )
    
    # ツールバー非表示・スクロールズーム無効化
    st.plotly_chart(
        fig, 
        use_container_width=True,
        config={'displayModeBar': False, 'staticPlot': False, 'scrollZoom': False}
    )

with tab2:
    st.subheader("📅 未来の家計簿ピンポイント診断")
    # 65歳、75歳、85歳時点の収支をピックアップ
    target_ages = [65, 75, 85]
    cols = st.columns(len(target_ages))
    
    for i, age in enumerate(target_ages):
        if age <= life_expectancy:
            row = df_result[df_result['年齢'] == age].iloc[0]
            with cols[i]:
                st.markdown(f"#### {age}歳時点")
                st.write(f"収入: **{int(row['収入']):,}** 万円")
                st.write(f"支出: **{int(row['支出']):,}** 万円")
                balance = row['収入'] - row['支出']
                st.metric("年間収支", f"{int(balance):,} 万円", delta_color="normal")
                st.caption(f"※インフレ考慮後の金額")

with tab3:
    st.subheader("🛡️ 必要な死亡保障額")
    # (前回同様のロジック、省略せずに記載)
    current_housing_yearly = 0
    if not buy_house:
        rent_val = st.session_state.get('current_rent', 10) if 'current_rent' in locals() else 10
        current_housing_yearly = rent_val * 12
    else:
        current_housing_yearly = monthly_maintenance * 12
        
    base_annual_expense = (monthly_expense_work * 12 + yearly_expense_special) + current_housing_yearly

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 前提条件")
        survivor_ratio = st.slider("遺族の生活費率 (%)", 50, 100, 70) / 100
        years_needed = st.number_input("保障期間 (年)", 1, 30, 20)
        
        total_needed_inflated = 0
        for y in range(years_needed):
            total_needed_inflated += (base_annual_expense * survivor_ratio) * ((1 + inflation_rate) ** y)
            
        pension_survivor = st.number_input("遺族年金見込み (月/万円)", 0, 30, 10)
        current_insurance = st.number_input("既加入の死亡保障 (万円)", 0, 10000, 0, step=100)
        
        shortfall = total_needed_inflated - (current_asset + pension_survivor * 12 * years_needed + current_insurance)

    with c2:
        if shortfall > 0:
            st.error(f"不足額: **{shortfall:,.0f} 万円**")
            st.write("これが、ご家族を守るために必要な追加保障額です。")
        else:
            st.success("十分な備えがあります。")

# CSVダウンロード
st.markdown("---")
csv = df_result.to_csv(index=False).encode('utf-8-sig')

st.download_button("📥 シミュレーション結果をCSVで保存", csv, "simulation_pro.csv", "text/csv")
