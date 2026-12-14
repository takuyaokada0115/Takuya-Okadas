"""2026年11月分（12月20日支給）総支給を算出。

データ源:
- HPBスタッフ別集計（両店）＋店販月別集計（両店・スタッフ別、店舗合計と完全一致検算済み）
- LINEタイムカード2026-11（parse_nov.py: 残業・土日祝・町田日数）
- freee人事労務 11月明細（支給月12月, 固定: 基本給/みなし残業代/皆勤手当）をAPI取得＝正

ルール（salon-payrollスキル準拠）:
- 売上インセンティブ = 合算総売上のルックアップ表（650k=6,500 … 100万=90,000、110万以上=10%）、65万未満=0
- 指名料 = 店販内「指名料」合計（両店合算）×100%
- 商品OP販売コミッション = (美容液[物販] + オプション) × 5%（四捨五入=floor(x+0.5)）。11月はHBL計上なし
- 店長手当20,000・町田業務支援手当10,000（谷本）
- 土日祝手当（対象=山口/横井/斉藤/渡邉・当月全土日祝出勤が条件で5,000。谷本/伊東=正社員で対象外）
  11月土日祝=10日[1,7,8,14,15,21,22,23,28,29]。全出勤: 斉藤10/10・渡邉10/10 → 5,000。
  山口5/10(病欠)・横井9/10(欠8) → 0。谷本/伊東 → 0。
- みなし残業枠内（社員25h/有期20h）・全員実残業<枠 → 追加残業0
- 基本給・みなし・皆勤はfreee値（API取得）を正とする。
- 山口: 11/30退職・実働8日・5日病欠(11/21,22,23,28,29)を欠勤(no work no pay)→freeeで欠勤控除。皆勤0・土日祝0。
"""
import math

def incentive(total):
    tbl = [(650000,6500),(700000,14000),(750000,22500),(800000,32000),
           (850000,42500),(900000,54000),(950000,76000),(1000000,90000)]
    if total >= 1100000:
        return round(total*0.10)
    pay = 0
    for th,amt in tbl:
        if total >= th: pay = amt
    return pay

def comm(bupan, option):          # 商品OP販売コミッション（四捨五入）
    return math.floor((bupan + option) * 0.05 + 0.5)

# 両店合算（店販内訳は各店＝スタッフ別集計の店販と完全一致・検算済み）
# uriage=合算総売上, shimei=指名料, biyoueki=美容液(物販), hbl=HBL(11月0), option=オプション
S = {
 "谷本": dict(uriage=700500, shimei=30400, biyoueki=29170, hbl=0, option=47550,
             base=217100, deemed=15400, kaikin=5000, tencho=20000, machida=10000, wkhol=0,  commute=12446),
             # 通勤=国領-下北沢定期9,566 + 下北沢町田往復720×4町田日(11/5,12,19,26)
 "伊東": dict(uriage=761750, shimei=11100, biyoueki=57800, hbl=0, option=52450,
             base=217100, deemed=12400, kaikin=6900, tencho=0, machida=0, wkhol=0, commute=0),
 "山口": dict(uriage=298180, shimei=1800,  biyoueki=20800, hbl=0, option=11600,
             base=213200, deemed=12400, kaikin=0, tencho=0, machida=0, wkhol=0, commute=3680),
             # 退職。基本給は5日欠勤控除後(freee画面で登録→自動計算)を要反映。
             # 通勤=海老名-町田 IC往復460×8出勤日=3,680(乗換案内確認)
 "横井": dict(uriage=656640, shimei=3300,  biyoueki=13800, hbl=0, option=25200,
             base=213200, deemed=12400, kaikin=6900, tencho=0, machida=0, wkhol=0, commute=None),
             # 通勤=登戸-下北沢定期(前月15,197) + 登戸-町田IC往復522×11月町田勤務日数(日数未確定)
             # => commute = 15197 + 522*machida_days
 "斉藤": dict(uriage=712660, shimei=3900,  biyoueki=54800, hbl=0, option=44100,
             base=212500, deemed=12400, kaikin=6900, tencho=0, machida=0, wkhol=5000, commute=12460),
             # 通勤=前月freee確定12,460。土日祝=全出勤5,000
 "渡邉": dict(uriage=663100, shimei=300,   biyoueki=4400,  hbl=0, option=37500,
             base=212500, deemed=12400, kaikin=6900, tencho=0, machida=0, wkhol=5000, commute=0),
             # 通勤=祖師ヶ谷大蔵-下北沢3ヶ月定期18,130を10月にまとめ支給済→11月0(要確認)。土日祝=全出勤5,000
}

order = ["谷本","伊東","山口","横井","斉藤","渡邉"]

def calc(d):
    inc = incentive(d["uriage"])
    com = comm(d["biyoueki"] + d["hbl"], d["option"])
    var = dict(インセンティブ=inc, 指名料=d["shimei"], 商品OPコミ=com,
               店長手当=d["tencho"], 町田支援=d["machida"], 土日祝=d["wkhol"],
               通勤=d["commute"])
    fix = dict(基本給=d["base"], みなし残業=d["deemed"], 皆勤=d["kaikin"])
    var_sum_excl_commute = inc + d["shimei"] + com + d["tencho"] + d["machida"] + d["wkhol"]
    fix_sum = sum(fix.values())
    if d["commute"] is None:
        gross = None
    else:
        gross = fix_sum + var_sum_excl_commute + d["commute"]
    return inc, com, var, fix, fix_sum, var_sum_excl_commute, gross

print("="*92)
print("2026年11月分（12/20支給）総支給  ※固定=freee値(API確認済)・変動=下記をfreee手入力")
print("="*92)
for n in order:
    d = S[n]
    inc, com, var, fix, fix_sum, vse, gross = calc(d)
    print(f"■ {n}")
    print(f"  [固定/freee] 基本給{fix['基本給']:,} みなし{fix['みなし残業']:,} 皆勤{fix['皆勤']:,}  (計{fix_sum:,})")
    print(f"  [変動/手入力] インセ{inc:,} 指名料{d['shimei']:,} 商品OPコミ{com:,} "
          f"店長{d['tencho']:,} 町田支援{d['machida']:,} 土日祝{d['wkhol']:,}  (通勤除く計{vse:,})")
    if gross is None:
        print(f"  通勤=未確定 → 総支給=(固定{fix_sum:,}+変動{vse:,}={fix_sum+vse:,}) ＋通勤 ＝ 確認待ち")
        if n == "山口":
            print(f"     ※山口は基本給213,200から5日欠勤控除(freee計算)を要反映")
    else:
        print(f"  通勤 {d['commute']:,} → 総支給 {gross:,}")
    print()
