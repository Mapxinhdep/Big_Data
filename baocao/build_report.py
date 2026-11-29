"""Dung bao cao do an tu file mau cua giang vien.

    py baocao/build_report.py                      # tao BaoCao_RealTimeFraudDetection.docx o thu muc goc
    powershell -ExecutionPolicy Bypass -File baocao\\finalize.ps1 -Docx BaoCao_RealTimeFraudDetection.docx

Buoc 2 mo file bang Microsoft Word de cap nhat muc luc, danh muc hinh/bang va so trang.
CANH BAO: chay lai script nay se GHI DE file bao cao, mat moi chinh sua tay trong Word.
Moi bang so lieu duoc doc truc tiep tu reports/ de khong sai lech khi chep tay.
"""
import copy
import csv
import json
import sys
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

sys.path.insert(0, str(Path(__file__).parent))
import docx_helpers as H
from docx_helpers import mfrac, mfunc_lim, mparen, mr, msub, msum, msup

ROOT = Path(__file__).resolve().parent.parent
REP, FIG = ROOT / "reports", ROOT / "reports" / "figures"
OUT = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "BaoCao_RealTimeFraudDetection.docx")
CENTER = WD_ALIGN_PARAGRAPH.CENTER


def vn(x, digits=0):
    """So theo kieu Viet Nam: 1.234.567,8"""
    return f"{float(x):,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def read_csv(name):
    with open(REP / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- so lieu
MODELS = {(r["model"], r["feature_set"]): r for r in read_csv("results_models.csv")}
IMB = read_csv("results_imbalance.csv")
BENCH = {(r["tag"], r["label"]): r for r in read_csv("benchmark.csv")}
VER = json.loads((REP / "stream_verify.json").read_text(encoding="utf-8"))
EDA = json.loads((REP / "eda_summary.json").read_text(encoding="utf-8"))
THRESHOLD = json.loads((ROOT / "models" / "model_meta.json").read_text())["thresholds"]["xgboost_full"]
LGB_ITER = json.loads((REP / "results" / "models__LightGBM__full.json").read_text(encoding="utf-8"))["best_iteration"]
XGB_ITER = json.loads((REP / "results" / "models__XGBoost__full.json").read_text(encoding="utf-8"))["best_iteration"]
CAPACITY = {t: json.loads((REP / "benchmark" / f"{t}__drain.json").read_text())["capacity_per_s_steady"] for t in ("baseline", "optimized")}
ORDER = ["Isolation Forest", "Logistic Regression (Spark)", "Random Forest (Spark)", "GBT (Spark)", "LightGBM", "XGBoost"]
XF, XB = MODELS[("XGBoost", "full")], MODELS[("XGBoost", "base")]
TOT, SPL = EDA["total"], EDA["splits"]
BEHAVIOR = ["cnt_1h", "cnt_24h", "cnt_7d", "cnt_30d", "amt_sum_24h", "amt_mean_30d", "amt_std_30d", "amt_max_30d", "amt_ratio_mean_30d",
            "amt_z_30d", "amt_ratio_max_30d", "log_secs_since_prev", "night_frac_30d", "cat_cnt_30d", "merch_cnt_30d"]
RUNS = {(r["model"], r["feature_set"]): r for r in (json.loads(p.read_text(encoding="utf-8")) for p in (REP / "results").glob("models__*.json"))}
_imp = RUNS[("LightGBM", "full")]["importance_gain"]
BEH_SHARE = 100 * sum(v for k, v in _imp.items() if k in BEHAVIOR) / sum(_imp.values())
VAL_BEST = max(RUNS.values(), key=lambda r: r["val_pr_auc"])
# thi nghiem bo sung (22/11/2026)
SEEDS = {(r["model"], r["feature_set"]): r for r in read_csv("seeds_summary.csv")}
SEED_RUNS = json.loads((REP / "seeds.json").read_text(encoding="utf-8"))
FV = json.loads((REP / "fault_verify.json").read_text(encoding="utf-8"))
PROTO = json.loads((REP / "split_protocol.json").read_text(encoding="utf-8"))
ERR = json.loads((REP / "error_analysis.json").read_text(encoding="utf-8"))
FAULT = json.loads((REP / "fault_test.json").read_text(encoding="utf-8"))
SCALE = read_csv("scaling.csv")


def m(model, fs, col, digits=3):
    return vn(MODELS[(model, fs)][col], digits)


def gain(model):
    return float(MODELS[(model, "full")]["pr_auc"]) - float(MODELS[(model, "base")]["pr_auc"])


def b(tag, label, col, digits=0):
    return vn(BENCH[(tag, label)][col], digits)


# ---------------------------------------------------------------- tai lieu tham khao (da kiem chung)
BIB = {
    "abdallah": "Abdallah A., Maarof M. A., Zainal A. (2016), “Fraud detection system: A survey”, Journal of Network and Computer Applications, 68, pp. 90–113.",
    "nilson": "The Nilson Report (2024), “Card Fraud Losses Worldwide in 2023”, The Nilson Report, https://nilsonreport.com/articles/card-fraud-losses-worldwide-in-2023/ (truy cập 11/2026).",
    "bahnsen": "Bahnsen A. C., Aouada D., Stojanovic A., Ottersten B. (2016), “Feature engineering strategies for credit card fraud detection”, Expert Systems with Applications, 51, pp. 134–142.",
    "dalpozzolo": "Dal Pozzolo A., Boracchi G., Caelen O., Alippi C., Bontempi G. (2018), “Credit Card Fraud Detection: A Realistic Modeling and a Novel Learning Strategy”, IEEE Transactions on Neural Networks and Learning Systems, 29(8), pp. 3784–3797.",
    "jurgovsky": "Jurgovsky J., Granitzer M., Ziegler K., Calabretto S., Portier P.-E., He-Guelton L., Caelen O. (2018), “Sequence classification for credit-card fraud detection”, Expert Systems with Applications, 100, pp. 234–245.",
    "scarff": "Carcillo F., Dal Pozzolo A., Le Borgne Y.-A., Caelen O., Mazzer Y., Bontempi G. (2018), “SCARFF: A scalable framework for streaming credit card fraud detection with Spark”, Information Fusion, 41, pp. 182–194.",
    "xgboost": "Chen T., Guestrin C. (2016), “XGBoost: A Scalable Tree Boosting System”, Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, pp. 785–794.",
    "lightgbm": "Ke G., Meng Q., Finley T., Wang T., Chen W., Ma W., Ye Q., Liu T.-Y. (2017), “LightGBM: A Highly Efficient Gradient Boosting Decision Tree”, Advances in Neural Information Processing Systems 30, pp. 3146–3154.",
    "iforest": "Liu F. T., Ting K. M., Zhou Z.-H. (2008), “Isolation Forest”, Proceedings of the 8th IEEE International Conference on Data Mining, pp. 413–422.",
    "smote": "Chawla N. V., Bowyer K. W., Hall L. O., Kegelmeyer W. P. (2002), “SMOTE: Synthetic Minority Over-sampling Technique”, Journal of Artificial Intelligence Research, 16, pp. 321–357.",
    "saito": "Saito T., Rehmsmeier M. (2015), “The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets”, PLoS ONE, 10(3), e0118432.",
    "kafka": "Kreps J., Narkhede N., Rao J. (2011), “Kafka: a Distributed Messaging System for Log Processing”, Proceedings of the 6th International Workshop on Networking Meets Databases (NetDB), Athens, Greece.",
    "sstreaming": "Armbrust M., Das T., Torres J., Yavuz B., Zhu S., Xin R., Ghodsi A., Stoica I., Zaharia M. (2018), “Structured Streaming: A Declarative API for Real-Time Applications in Apache Spark”, Proceedings of the 2018 International Conference on Management of Data (SIGMOD), pp. 601–613.",
    "sparkov": "kartik2112, “Credit Card Transactions Fraud Detection Dataset”, Kaggle, https://www.kaggle.com/datasets/kartik2112/fraud-detection; dữ liệu sinh bằng công cụ Sparkov Data Generation của Harris B., https://github.com/namebrandon/Sparkov_Data_Generation (truy cập 11/2026).",
    "flink": "Carbone P., Katsifodimos A., Ewen S., Markl V., Haridi S., Tzoumas K. (2015), “Apache Flink: Stream and Batch Processing in a Single Engine”, Bulletin of the IEEE Computer Society Technical Committee on Data Engineering, 38(4), pp. 28–38.",
    # bo sung 22/11/2026: tai lieu 2020-2025 (da kiem tra ten, tac gia, noi dang, nam)
    "lucas": "Lucas Y., Jurgovsky J. (2020), “Credit card fraud detection using machine learning: A survey”, arXiv preprint arXiv:2010.06479.",
    "cherif": "Cherif A., Badhib A., Ammar H., Alshehri S., Kalkatawi M., Imine A. (2023), “Credit card fraud detection in the era of disruptive technologies: A systematic review”, Journal of King Saud University – Computer and Information Sciences, 35(1), pp. 145–174.",
    "btoush": "Btoush E. A. L. M., Zhou X., Gururajan R., Chan K. C., Genrich R., Sankaran P. (2023), “A systematic review of literature on credit card cyber fraud detection using machine and deep learning”, PeerJ Computer Science, 9, e1278.",
    "breskuviene": "Breskuvienė D., Dzemyda G. (2024), “Enhancing credit card fraud detection: highly imbalanced data case”, Journal of Big Data, 11, 182.",
    "shah": "Shah D., Sharma L. K. (2025), “Contrastive Study of Machine Learning Techniques for Credit Card Fraud Detection”, Indian Journal of Science and Technology, 18(16), pp. 1248–1259.",
    "kabane": "Kabane S. (2024), “Impact of Sampling Techniques and Data Leakage on XGBoost Performance in Credit Card Fraud Detection”, arXiv preprint arXiv:2412.07437.",
}

# ---------------------------------------------------------------- mo mau, giu trang bia
R = H.Report(str(ROOT / "MauBaocaoBigData.docx"))
R.bib = BIB
body = R.body
kids = list(body)
front_sect = copy.deepcopy(kids[90].find(qn("w:pPr")).find(qn("w:sectPr")))   # phan mo dau: so trang La Ma
declaration = kids[54:69]      # trang cam doan cua mau (giu nguyen loi van, chi doi "toi" -> "chung toi")
assessment = kids[69:73]       # trang danh gia cua giang vien
rubric = copy.deepcopy(kids[333])  # bang tu danh gia cua mau
H.strip_comments(body)

TOPIC = ["ĐỀ TÀI: PHÁT HIỆN GIAN LẬN GIAO DỊCH THẺ", "THEO THỜI GIAN THỰC", "(REAL-TIME FRAUD DETECTION)"]
S1, S2 = "[HỌ TÊN SINH VIÊN 1] – [MSSV]", "[HỌ TÊN SINH VIÊN 2] – [MSSV]"
for course, spacer, drop in ((7, 8, (9, 10, 11)), (32, 33, (34, 35, 36))):
    anchor = kids[spacer]
    for line in reversed(TOPIC):               # chen 3 dong ten de tai sau dong ten mon hoc
        el = copy.deepcopy(kids[course])
        H.set_runs(el, [line])
        anchor.addnext(el)
    for i in drop:                             # bo bot dong trong de trang bia van vua 1 trang
        body.remove(kids[i])
H.set_runs(kids[17], ["Người thực hiện", ":", "   ", S1])
H.set_runs(kids[18], [S2])
H.set_runs(kids[19], ["Lớp       ", ":    [LỚP]"])
H.set_runs(kids[20], ["Khoá    ", " :    [KHÓA]"])
H.set_runs(kids[25], ["TRƯỜNG ĐẠI HỌC CÔNG NGHIỆP TP HỒ CHÍ MINH"])   # mau go nham "CONG N5HIEP"
H.set_runs(kids[29], [""])                                                # mau co so "6" thua
H.set_runs(kids[39], ["Người thực hiện:", "    " + S1])
H.set_runs(kids[40], [S2])
H.set_runs(kids[41], ["Lớp       ", ":    [LỚP]"])
H.set_runs(kids[42], ["Khoá    ", " :    [KHÓA]"])
H.set_runs(kids[57], [
    "Chúng tôi xin cam đoan đây là sản phẩm đồ án của riêng chúng tôi và được sự hướng dẫn của TS. Bùi Thanh Hùng. Các nội dung nghiên cứu, "
    "kết quả trong đề tài này là trung thực và chưa công bố dưới bất kỳ hình thức nào trước đây. Những số liệu trong các bảng biểu phục vụ "
    "cho việc phân tích, nhận xét, đánh giá được chính tác giả thu thập từ các nguồn khác nhau có ghi rõ trong phần tài liệu tham khảo."])
H.set_runs(kids[59], [
    "Nếu phát hiện có bất kỳ sự gian lận nào chúng tôi xin hoàn toàn chịu trách nhiệm về nội dung ", "đồ án", " của mình. ", "Trường đại học ",
    "Công nghiệp TP Hồ Chí Minh", " không liên quan đến những vi phạm tác quyền, bản quyền do chúng tôi gây ra trong quá trình thực hiện (nếu có)."])
H.set_runs(kids[65], ["[Họ tên sinh viên 1]"])
H.set_runs(kids[67], ["[Họ tên sinh viên 2]"])

for el in kids[51:-1]:          # xoa phan huong dan cua mau; noi dung moi duoc them o duoi
    if el.getparent() is body:
        body.remove(el)

P, HD, BL = R.para, R.heading, R.bullets

# ================================================================ PHAN MO DAU
HD(0, "LỜI CẢM ƠN", center=True)
P("Trước hết, chúng em xin gửi lời cảm ơn chân thành đến TS. Bùi Thanh Hùng, giảng viên môn Giới thiệu về Dữ liệu lớn, người đã định hướng "
  "đề tài, cung cấp mẫu báo cáo và có những góp ý quý báu trong suốt quá trình học. Những kiến thức thầy truyền đạt về xử lý song song, "
  "xử lý luồng và các nền tảng dữ liệu lớn là cơ sở để chúng em thực hiện đồ án này.")
P("Chúng em cũng xin cảm ơn Khoa Công nghệ Thông tin, Trường Đại học Công nghiệp TP. Hồ Chí Minh đã tạo điều kiện học tập, và cảm ơn các bạn "
  "trong lớp đã trao đổi, góp ý trong quá trình làm đồ án.")
P("Do thời gian và kinh nghiệm còn hạn chế, đồ án khó tránh khỏi thiếu sót. Chúng em rất mong nhận được nhận xét của thầy để hoàn thiện hơn.")
R.page_break()
R.append_elements(declaration)
R.append_elements(assessment)

HD(0, "TÓM TẮT", center=True, page_break=True)
P("Gian lận giao dịch thẻ chỉ ngăn chặn được nếu phát hiện ngay khi giao dịch phát sinh. Đồ án xây dựng hệ thống phát hiện gian lận "
  "thẻ tín dụng theo thời gian thực trên nền tảng dữ liệu lớn, đánh giá cả chất lượng phát hiện lẫn hiệu năng xử lý.")
P("Về phương pháp, giao dịch được đưa vào hàng đợi Apache Kafka và xử lý bằng Spark Structured Streaming. Với mỗi giao dịch, hệ thống tính "
  "22 đặc trưng cơ bản và 15 đặc trưng hành vi từ lịch sử 30 ngày của thẻ, giữ trong trạng thái của luồng. Mô hình XGBoost chấm "
  "điểm từng giao dịch; giao dịch vượt ngưỡng trở thành cảnh báo trên bảng theo dõi. Mô hình được "
  f"huấn luyện ngoại tuyến trên bộ dữ liệu Sparkov gồm {vn(TOT['rows'])} giao dịch, trong đó chỉ {vn(TOT['fraud_rate_pct'], 2)}% là gian lận, "
  "và được so sánh với năm mô hình khác (Logistic Regression, Random Forest, GBT, LightGBM, Isolation Forest).")
P(f"Về kết quả, trên tập kiểm tra tách theo thời gian gồm {vn(SPL['test']['rows'])} giao dịch, XGBoost với đầy đủ đặc trưng đạt PR-AUC "
  f"{m('XGBoost', 'full', 'pr_auc')}, Precision {m('XGBoost', 'full', 'precision')}, Recall {m('XGBoost', 'full', 'recall')} và F1 "
  f"{m('XGBoost', 'full', 'f1')}. Đặc trưng hành vi cải thiện mọi mô hình; PR-AUC của các mô hình cây tăng từ "
  f"{vn(min(gain(k) for k in ORDER[2:]), 2)} đến {vn(max(gain(k) for k in ORDER[2:]), 2)}. Luồng thời gian thực cho đúng các cảnh báo như "
  "mô hình ngoại tuyến và không mất giao dịch kể cả khi job bị giết giữa chừng. Sau khi tối ưu, độ trễ trung vị là "
  f"{vn(float(BENCH[('optimized', 'rate500')]['latency_p50_ms']) / 1000, 2)}–{vn(float(BENCH[('optimized', 'rate4000')]['latency_p50_ms']) / 1000, 2)} "
  "giây ở tốc độ 500–4.000 giao dịch mỗi giây, giảm khoảng bốn lần so với bản đầu; năng lực tối đa khoảng "
  f"{vn(round(CAPACITY['optimized'], -3))} giao dịch mỗi giây trên một máy.")
P("Nhận xét: trên dữ liệu mất cân bằng mạnh, cần dùng PR-AUC, Precision và Recall thay cho Accuracy; chia dữ liệu ngẫu nhiên hoặc lấy mẫu "
  "lại trước khi chia làm kết quả cao giả tạo; phần lớn độ trễ đến từ chi phí cố định của mỗi micro-batch chứ không từ mô hình; khi dữ "
  "liệu tăng tới 10 lần, bộ nhớ và ổ đĩa của một máy đơn nghẽn trước CPU. Hạn chế chính là dữ liệu giả lập và thực nghiệm chạy trên một "
  "máy.")
R.section_break(front_sect)

# ================================================================ MUC LUC, DANH MUC
HD(0, "MỤC LỤC", center=True)
R.toc()

HD(0, "DANH MỤC KÍ HIỆU VÀ CHỮ VIẾT TẮT", center=True, page_break=True)
P("**CÁC KÝ HIỆU**", indent=False)
R.table("", "", ["Ký hiệu", "Ý nghĩa"], [
    ["TP, FP, FN, TN", "Số giao dịch gian lận bị cảnh báo (đúng), hợp lệ bị cảnh báo (sai), gian lận bị bỏ sót, hợp lệ không bị cảnh báo"],
    ["P, R", "Precision và Recall"],
    ["ŷ", "Điểm rủi ro mô hình gán cho một giao dịch, trong khoảng từ 0 đến 1"],
    ["τ", "Ngưỡng cảnh báo: giao dịch có điểm từ τ trở lên bị cảnh báo"],
    ["p50, p95, p99", "Phân vị 50 (trung vị), 95 và 99 của độ trễ"],
], [3.6, 12.4], size=12, numbered=False)
P("**CÁC CHỮ VIẾT TẮT**", indent=False)
R.table("", "", ["Viết tắt", "Ý nghĩa"], [
    ["AP", "Average Precision, cách tính diện tích dưới đường cong Precision–Recall"],
    ["AUC", "Area Under the Curve, diện tích dưới đường cong"],
    ["EDA", "Exploratory Data Analysis, phân tích khám phá dữ liệu"],
    ["GBT", "Gradient-Boosted Trees, cây tăng cường gradient"],
    ["JSON", "JavaScript Object Notation, định dạng bản tin giao dịch"],
    ["LR", "Logistic Regression, hồi quy logistic"],
    ["PR-AUC", "Diện tích dưới đường cong Precision–Recall"],
    ["RF", "Random Forest, rừng ngẫu nhiên"],
    ["ROC-AUC", "Diện tích dưới đường cong ROC (Receiver Operating Characteristic)"],
    ["SMOTE", "Synthetic Minority Over-sampling Technique, sinh mẫu nhân tạo cho lớp thiểu số"],
], [3.6, 12.4], size=12, numbered=False)

HD(0, "DANH MỤC CÁC HÌNH VẼ", center=True, page_break=True)
R.list_of("Hình")
HD(0, "DANH MỤC CÁC BẢNG", center=True, page_break=True)
R.list_of("Bảng")

# ================================================================ CHUONG 1
HD(0, "CHƯƠNG 1 – PHÁT HIỆN GIAN LẬN GIAO DỊCH THẺ THEO THỜI GIAN THỰC", center=True, page_break=True)

# ---------------------------------------------------------------- 1.1
HD(1, "1.1 Giới thiệu về bài toán")
HD(2, "1.1.1 Bài toán")
P("Phát hiện gian lận giao dịch thẻ (credit card fraud detection) là bài toán xác định, trong dòng giao dịch thanh toán, những giao dịch "
  "không do chủ thẻ hợp pháp thực hiện, chẳng hạn do thẻ bị đánh cắp, bị sao chép hoặc bị lộ thông tin. Về mặt học máy, đây là bài toán "
  "phân loại nhị phân: mỗi giao dịch được gán một điểm rủi ro, và giao dịch có điểm vượt ngưỡng bị cảnh báo để chặn lại hoặc chuyển cho "
  "bộ phận điều tra.")
P("Điểm khác biệt của phiên bản *thời gian thực* là quyết định phải được đưa ra ngay khi giao dịch phát sinh, trong khi dữ liệu không "
  "ngừng đổ về. Hệ thống vì thế không thể đọc toàn bộ dữ liệu rồi mới tính toán như cách xử lý theo lô, mà phải xử lý từng nhóm nhỏ giao "
  "dịch vừa đến và duy trì trạng thái (lịch sử chi tiêu của từng thẻ) giữa các lần xử lý. Đây là lý do bài toán thuộc phạm vi dữ liệu lớn: "
  "khối lượng lớn, tốc độ đến cao và phải xử lý liên tục.")
P("Khảo sát của Abdallah và cộng sự [@abdallah] nêu bốn khó khăn chung của các hệ thống phát hiện gian lận: phân bố lớp lệch mạnh (giao dịch "
  "gian lận chiếm tỷ lệ rất nhỏ), hành vi thay đổi theo thời gian (concept drift), yêu cầu phát hiện theo thời gian thực, và khối lượng dữ "
  "liệu lớn. Các khảo sát gần đây xác nhận những khó khăn này vẫn còn nguyên: Lucas và Jurgovsky [@lucas] phân tích hiện tượng phân bố "
  "dữ liệu thay đổi theo thời gian khi chủ thẻ đổi thói quen và kẻ gian đổi chiến thuật; Btoush và cộng sự [@btoush] tổng hợp 181 bài "
  "báo tạp chí giai đoạn 2019–2021 và nhấn mạnh dữ liệu thẻ lệch lớp rất mạnh; Cherif và cộng sự [@cherif] xem xét 40 công trình giai đoạn "
  "2015–2021 và chỉ ra rằng phân tích dữ liệu lớn và học máy quy mô lớn vẫn là hướng cần nghiên cứu thêm. Cả bốn khó khăn đều xuất hiện "
  "trong đồ án.")
HD(2, "1.1.2 Ý nghĩa của bài toán")
P("Theo Nilson Report, tổng thiệt hại do gian lận thẻ thanh toán trên toàn thế giới năm 2023 là 33,83 tỷ USD, tương đương 6,58 cent trên "
  "mỗi 100 USD giá trị giao dịch [@nilson]. Bài toán có ý nghĩa ở ba mặt:")
BL([
    "**Kinh tế:** phát hiện ngay lúc giao dịch phát sinh cho phép chặn trước khi tiền rời khỏi tài khoản; phát hiện sau vài giờ hay vài ngày "
    "thì thiệt hại đã xảy ra.",
    "**Trải nghiệm khách hàng:** cảnh báo sai làm giao dịch hợp lệ bị từ chối. Hệ thống tốt phải bắt được nhiều gian lận (Recall cao) mà ít "
    "làm phiền khách hàng (Precision cao).",
    "**Kỹ thuật dữ liệu lớn:** đây là một ứng dụng xử lý luồng điển hình, kết hợp hàng đợi thông điệp, bộ máy xử lý luồng có trạng thái và mô "
    "hình học máy. Cách thiết kế và các bài học về hiệu năng áp dụng được cho nhiều bài toán phân tích thời gian thực khác.",
])
P("Trong phạm vi môn học, đồ án hiện thực trọn vẹn một đường ống từ dữ liệu thô đến cảnh báo trên bảng theo dõi, và đo đạc đường ống đó "
  "bằng số liệu thực nghiệm thay vì chỉ huấn luyện một mô hình trên dữ liệu tĩnh.")

# ---------------------------------------------------------------- 1.2
HD(1, "1.2 Phân tích yêu cầu của bài toán")
HD(2, "1.2.1 Yêu cầu của bài toán")
P("Về chức năng, hệ thống phải:")
BL([
    "Tiếp nhận dòng giao dịch liên tục, không làm mất và không xử lý trùng giao dịch.",
    "Với mỗi giao dịch, tính được các đặc trưng mô tả hành vi gần đây của thẻ, chỉ dựa trên những giao dịch đã xảy ra trước đó.",
    "Chấm điểm bằng mô hình học máy và phát cảnh báo cho giao dịch có điểm vượt ngưỡng.",
    "Lưu kết quả và hiển thị tình trạng của luồng trên bảng theo dõi.",
])
P("Về chất lượng, hệ thống phải:")
BL([
    "**Có độ trễ thấp:** mục tiêu của đồ án là độ trễ trung vị dưới 1 giây, tính từ lúc giao dịch được gửi đến lúc chấm điểm xong.",
    "**Có thông lượng đủ lớn:** xử lý ổn định hàng nghìn giao dịch mỗi giây trên một máy đơn.",
    "**Nhất quán giữa huấn luyện và vận hành:** đặc trưng tính trong luồng phải trùng với đặc trưng lúc huấn luyện. Nếu lệch, chất lượng "
    "mô hình khi vận hành sẽ khác với kết quả đánh giá mà không ai biết.",
    "**Chịu lỗi:** khởi động lại không làm mất trạng thái của các thẻ.",
    "**Được đánh giá đúng:** dữ liệu mất cân bằng mạnh nên phải dùng độ đo phù hợp, và phải chia dữ liệu theo thời gian để mô hình không "
    "được nhìn thấy tương lai.",
])
HD(2, "1.2.2 Các phương pháp giải quyết bài toán")
P("Các hướng tiếp cận đã có chia thành bốn nhóm: học có giám sát trên đặc trưng do con người thiết kế; học theo chuỗi giao dịch bằng mạng "
  "nơ-ron; phát hiện bất thường không cần nhãn; và các kiến trúc hệ thống xử lý luồng. Dưới đây là sáu công trình tiêu biểu, bắt đầu từ "
  "bài khảo sát đã nêu ở mục 1.1 và kết thúc bằng một công trình năm 2025 dùng đúng bộ dữ liệu của đồ án.")
P("**(1) Abdallah A., Maarof M. A., Zainal A. (2016), “Fraud detection system: A survey” [@abdallah].** Bài khảo sát tổng hợp các hệ thống "
  "phát hiện gian lận trong năm lĩnh vực thương mại điện tử: thẻ tín dụng, viễn thông, bảo hiểm y tế, bảo hiểm ô tô và đấu giá trực tuyến. "
  "Với mỗi lĩnh vực, bài báo nêu các loại gian lận, các kỹ thuật hiện đại và hướng nghiên cứu. Kết quả chính là bốn thách thức chung đã nêu "
  "ở mục 1.1.1. Vì là bài khảo sát, công trình không có thực nghiệm so sánh các phương pháp trên cùng một bộ dữ liệu.")
P("**(2) Bahnsen A. C., Aouada D., Stojanovic A., Ottersten B. (2016), “Feature engineering strategies for credit card fraud detection” "
  "[@bahnsen].** Bài báo mở rộng chiến lược gộp giao dịch (transaction aggregation): với mỗi giao dịch, tính các thống kê về những giao dịch "
  "trước đó của cùng thẻ trong một cửa sổ thời gian. Bài báo còn đề xuất đặc trưng chu kỳ, mô tả thời điểm giao dịch trong ngày bằng phân "
  "phối von Mises. Thực nghiệm dùng dữ liệu giao dịch thẻ thật. Kết quả: thêm đặc trưng chu kỳ làm mức tiết kiệm "
  "(savings, một độ đo nhạy chi phí) tăng trung bình 13%. Hạn chế: đánh giá ngoại tuyến, chưa đề cập cách tính các đặc trưng gộp trong một "
  "hệ thống xử lý luồng.")
P("**(3) Dal Pozzolo A., Boracchi G., Caelen O., Alippi C., Bontempi G. (2018), “Credit Card Fraud Detection: A Realistic Modeling and a "
  "Novel Learning Strategy” [@dalpozzolo].** Bài báo hình thức hóa điều kiện vận hành thực tế của hệ thống phát hiện gian lận: mỗi ngày điều "
  "tra viên chỉ kiểm tra được một số ít cảnh báo, còn nhãn của các giao dịch khác đến trễ nhiều ngày. Các tác giả chỉ ra độ đo phù hợp và "
  "đề xuất huấn luyện riêng hai bộ phân loại, một trên phản hồi của điều tra viên và một trên dữ liệu có nhãn đến trễ, rồi kết hợp điểm của "
  "chúng. Thực nghiệm dùng luồng hơn 75 triệu giao dịch thật trong ba năm. Kết quả: cách học này xử lý được đồng thời mất cân bằng lớp, "
  "concept drift và độ trễ của nhãn; bài báo cũng cho thấy tác động của mất cân bằng và concept drift trên dữ liệu thật. Hạn chế: dữ liệu "
  "không công khai nên khó tái lập, và bài báo tập trung vào chiến lược học chứ không vào hạ tầng xử lý luồng.")
P("**(4) Jurgovsky J. và cộng sự (2018), “Sequence classification for credit-card fraud detection” [@jurgovsky].** Bài báo coi phát hiện "
  "gian lận là bài toán phân loại chuỗi: mạng LSTM đọc chuỗi giao dịch của thẻ, và được so với Random Forest. Thực nghiệm dùng dữ liệu giao "
  "dịch thật, tách riêng giao dịch trực tuyến và giao dịch tại điểm bán. Kết quả: LSTM cải thiện độ chính xác với giao dịch tại điểm bán, "
  "nơi chủ thẻ có mặt, nhưng không cải thiện với giao dịch trực tuyến; đặc trưng gộp thủ công giúp ích nhiều cho giao dịch trực tuyến; các "
  "tác giả gợi ý kết hợp cách tiếp cận theo chuỗi và không theo chuỗi. Hạn chế: lợi ích của LSTM không đồng đều giữa các loại giao dịch, trong khi mô hình "
  "tốn chi phí huấn luyện hơn và khó giải thích hơn mô hình cây.")
P("**(5) Carcillo F. và cộng sự (2018), “SCARFF: A scalable framework for streaming credit card fraud detection with Spark” [@scarff].** "
  "Đây là công trình gần với đồ án nhất. SCARFF tích hợp Kafka để thu nhận giao dịch, Spark Streaming để gộp đặc trưng và phân loại, "
  "Cassandra để lưu trữ, và dùng cách học của [@dalpozzolo] với Balanced Random Forest. Thực nghiệm dùng 8.356.811 giao dịch thương mại "
  "điện tử thật trong 40 ngày (18/10 đến 26/11/2014) của gần 2 triệu thẻ, trong đó 0,4% là gian lận. Kết quả: trên cụm 10 máy, mỗi máy 24 "
  "nhân và 80 GB RAM, hệ thống chạy ổn định đến 200 giao dịch mỗi giây, so với 2,4 giao dịch mỗi giây mà đối tác của nhóm tác giả đang xử "
  "lý. Hạn chế: Spark Streaming được cấu hình xử lý theo lô 240 giây nên cảnh báo không tức thời; các tác giả cũng nêu khó khăn khi kết hợp "
  "nhiều công cụ, ví dụ truy vấn Cassandra từ Spark.")
P("**(6) Shah D., Sharma L. K. (2025), “Contrastive Study of Machine Learning Techniques for Credit Card Fraud Detection” [@shah].** "
  "Công trình dùng đúng bộ dữ liệu giả lập Sparkov của đồ án để so sánh năm thuật toán: Logistic Regression, SVM, Decision Tree, Random "
  "Forest và XGBoost. Dữ liệu được chia theo ba tỷ lệ huấn luyện – kiểm tra 60:40, 70:30 và 80:20, dùng SMOTE để cân bằng lớp và kiểm định "
  "chéo 10 lần. Kết quả: XGBoost tốt nhất với Precision tới 99,05% và Recall tới 99,81%; Decision Tree và Random Forest đạt Precision "
  "96,86% và 94,65%, Recall 99,08% và 99,49%. Hạn chế: tóm tắt không nêu việc tách dữ liệu theo thời gian cũng như thời điểm áp dụng "
  "SMOTE (trước hay sau khi chia), nên kết quả khó so sánh trực tiếp với cách đánh giá của đồ án (mục 1.5.6).")
P("{tab:related} tóm tắt sáu công trình trên.")
R.table("related", "Tóm tắt các công trình liên quan", ["Công trình", "Phương pháp", "Dữ liệu thực nghiệm", "Kết quả chính", "Hạn chế"], [
    ["Abdallah và cộng sự, 2016 [@abdallah]", "Khảo sát hệ thống phát hiện gian lận ở 5 lĩnh vực", "Không có (bài khảo sát)",
     "Nêu 4 thách thức: lệch lớp, concept drift, thời gian thực, dữ liệu lớn", "Không so sánh định lượng trên cùng dữ liệu"],
    ["Bahnsen và cộng sự, 2016 [@bahnsen]", "Đặc trưng gộp theo thẻ; đặc trưng chu kỳ (von Mises)", "Dữ liệu giao dịch thẻ thật",
     "Mức tiết kiệm tăng trung bình 13% khi thêm đặc trưng chu kỳ", "Đánh giá ngoại tuyến"],
    ["Dal Pozzolo và cộng sự, 2018 [@dalpozzolo]", "Mô hình hóa điều kiện vận hành; hai bộ phân loại (phản hồi và nhãn trễ)", "Hơn 75 triệu giao dịch thật trong 3 năm",
     "Xử lý đồng thời lệch lớp, concept drift và nhãn đến trễ", "Dữ liệu không công khai; không bàn về hạ tầng"],
    ["Jurgovsky và cộng sự, 2018 [@jurgovsky]", "LSTM trên chuỗi giao dịch, so với Random Forest", "Giao dịch thật, tách trực tuyến và tại điểm bán",
     "LSTM tốt hơn với giao dịch tại điểm bán; đặc trưng gộp giúp giao dịch trực tuyến", "Lợi ích không đồng đều; khó giải thích"],
    ["Carcillo và cộng sự, 2018 [@scarff]", "Kafka + Spark Streaming + Cassandra; Balanced Random Forest", "8.356.811 giao dịch thật trong 40 ngày, 0,4% gian lận",
     "Ổn định đến 200 giao dịch/giây trên cụm 10 máy", "Lô 240 giây, cảnh báo không tức thời"],
    ["Shah và Sharma, 2025 [@shah]", "So sánh 5 thuật toán; SMOTE; kiểm định chéo 10 lần", "Bộ Sparkov (cùng bộ với đồ án)",
     "XGBoost tốt nhất: Precision tới 99,05%, Recall tới 99,81%", "Không nêu tách theo thời gian; khó so sánh trực tiếp"],
], [2.9, 3.6, 3.1, 3.5, 2.9], size=10)
P("Về thuật toán, các mô hình tăng cường gradient trên cây quyết định như XGBoost [@xgboost] và LightGBM [@lightgbm] hiện là lựa chọn phổ "
  "biến cho dữ liệu dạng bảng. Khi không có nhãn, Isolation Forest [@iforest] phát hiện điểm bất thường bằng cách đo mức độ dễ cô lập của "
  "mỗi điểm. Với mất cân bằng lớp, hai cách thường dùng là đặt trọng số lớp và lấy mẫu lại, trong đó SMOTE [@smote] sinh mẫu nhân tạo cho "
  "lớp thiểu số; Breskuvienė và Dzemyda [@breskuviene] đề xuất chọn đặc trưng bằng bản đồ tự tổ chức (SOM) cho dữ liệu lớn mất cân bằng "
  "mạnh. Kabane [@kabane] chỉ ra rằng lấy mẫu lại trước khi chia dữ liệu gây rò rỉ thông tin và làm kết quả cao giả tạo; việc lấy mẫu chỉ "
  "nên áp dụng trên tập huấn luyện sau khi chia. Về đánh giá, Saito và Rehmsmeier [@saito] chỉ ra rằng trên dữ liệu mất cân bằng, đường cong Precision–Recall cho nhiều "
  "thông tin hơn đường cong ROC. Về nền tảng, Kafka [@kafka] là hàng đợi thông điệp phân tán lưu bền và phát lại được, còn Structured "
  "Streaming [@sstreaming] là giao diện xử lý luồng dạng khai báo của Apache Spark, dùng chung bộ máy với xử lý theo lô.")
P("Bốn nhận xét rút ra từ các công trình trên. Thứ nhất, đặc trưng gộp theo thẻ là yếu tố quyết định, kể cả khi dùng mô hình chuỗi "
  "[@bahnsen, @jurgovsky]. Thứ hai, việc đánh giá phải tính đến mất cân bằng lớp và trình tự thời gian [@dalpozzolo, @saito]. Thứ ba, kiến "
  "trúc Kafka kết hợp Spark đã được chứng minh là mở rộng được [@scarff], nhưng độ trễ trong công trình đó ở mức phút. Thứ tư, các kết quả "
  "rất cao công bố trên cùng bộ dữ liệu [@shah] phụ thuộc nhiều vào cách chia dữ liệu và thời điểm lấy mẫu lại [@kabane], nên cần được so "
  "sánh thận trọng.")
HD(2, "1.2.3 Phương pháp đề xuất giải quyết bài toán")
P("Từ phân tích trên, đồ án chọn hướng: thu nhận giao dịch bằng Kafka, xử lý bằng Spark Structured Streaming có trạng thái theo thẻ, và "
  "chấm điểm bằng mô hình tăng cường gradient trên cây quyết định. Lý do lựa chọn:")
BL([
    "**Đặc trưng gộp theo thẻ kết hợp mô hình cây** cho chất lượng cao với chi phí thấp. Mô hình cây huấn luyện nhanh trên CPU, chấm điểm "
    "trong vài mili giây cho hàng trăm giao dịch, và cho biết đặc trưng nào quan trọng. Kết quả của [@jurgovsky] cho thấy mô hình chuỗi "
    "không vượt trội rõ ràng so với hướng này.",
    "**Structured Streaming** cung cấp trạng thái chịu lỗi và dùng chung bộ máy với xử lý theo lô [@sstreaming]. Nhờ đó cùng một đoạn mã "
    "Spark tính đặc trưng cơ bản cho cả lúc huấn luyện và lúc vận hành, giảm nguy cơ lệch giữa hai môi trường.",
    "**Kafka** tách nguồn giao dịch khỏi phần xử lý, lưu bền bản tin và cho phép phát lại [@kafka], nên phần xử lý có thể dừng rồi chạy "
    "tiếp mà không mất dữ liệu.",
    "**Micro-batch ngắn:** khác với lô 240 giây của [@scarff], đồ án cho các micro-batch chạy nối tiếp nhau, mỗi batch dưới 1 giây, để "
    "cảnh báo gần như tức thời.",
])
P("So với các công trình đã nêu, đồ án có ba điểm riêng. Một là đối chiếu từng giao dịch giữa kết quả của luồng và kết quả ngoại tuyến "
  "để kiểm chứng tính nhất quán. Hai là đo và phân tích nguyên nhân độ trễ của luồng, rồi tối ưu dựa trên số đo. Ba là so sánh sáu mô hình, "
  "mỗi mô hình chạy có và không có đặc trưng hành vi, để định lượng đóng góp của nhóm đặc trưng này.")

# ---------------------------------------------------------------- 1.3
HD(1, "1.3 Phương pháp giải quyết bài toán")
HD(2, "1.3.1 Mô hình tổng quát")
P("{fig:arch} trình bày mô hình tổng quát của hệ thống, gồm hai luồng công việc. Luồng huấn luyện chạy ngoại tuyến trên dữ liệu lịch sử "
  "để tạo ra mô hình và ngưỡng cảnh báo. Luồng thời gian thực dùng mô hình đó để chấm điểm từng giao dịch vừa phát sinh.")
dg = H.Diagram(16.0, 8.1)
dg.label(0.0, 0.0, 9.0, 0.5, "Luồng xử lý thời gian thực")
dg.box(0.0, 1.9, 2.5, 1.6, ["Nguồn giao dịch", "(producer phát lại", "tập kiểm tra)"], bold_first=True, size_pt=9)
dg.box(3.2, 1.9, 2.5, 1.6, ["Apache Kafka", "topic", "transactions"], bold_first=True, size_pt=9)
dg.box(6.4, 0.6, 6.6, 4.2, ["Spark Structured Streaming", "(xử lý theo micro-batch)"], bold_first=True, size_pt=9, anchor="t")
dg.box(6.7, 1.55, 6.0, 1.1, ["1. Trạng thái theo thẻ (lịch sử 30 ngày)", "→ 15 đặc trưng hành vi"], size_pt=9)
dg.box(6.7, 2.75, 6.0, 0.7, ["2. 22 đặc trưng cơ bản của giao dịch"], size_pt=9)
dg.box(6.7, 3.55, 6.0, 1.1, ["3. Chấm điểm bằng XGBoost,", "so điểm với ngưỡng cảnh báo"], size_pt=9)
dg.box(13.6, 0.9, 2.4, 1.2, ["Kafka", "topic alerts"], bold_first=True, size_pt=9)
dg.box(13.6, 2.6, 2.4, 1.4, ["Parquet", "(mọi giao dịch", "đã chấm điểm)"], bold_first=True, size_pt=9)
dg.box(13.6, 4.6, 2.4, 1.2, ["Bảng theo dõi", "(Streamlit)"], bold_first=True, size_pt=9)
dg.arrow(2.5, 2.7, 3.2, 2.7)
dg.arrow(5.7, 2.7, 6.4, 2.7)
dg.arrow(13.0, 1.5, 13.6, 1.5)
dg.arrow(13.0, 3.3, 13.6, 3.3)
dg.arrow(14.8, 4.0, 14.8, 4.6)
dg.label(0.0, 5.6, 9.0, 0.5, "Luồng huấn luyện (ngoại tuyến)")
dg.box(0.0, 6.3, 2.8, 1.6, ["Dữ liệu lịch sử", "(Parquet: huấn luyện", "và validation)"], bold_first=True, size_pt=9)
dg.box(3.5, 6.3, 2.5, 1.6, ["Spark", "tạo 37 đặc trưng"], bold_first=True, size_pt=9)
dg.box(6.7, 6.3, 3.2, 1.6, ["Huấn luyện, so sánh", "6 mô hình; chọn ngưỡng", "trên validation"], bold_first=True, size_pt=9)
dg.box(10.6, 6.3, 2.4, 1.6, ["Mô hình XGBoost", "+ ngưỡng cảnh báo"], bold_first=True, size_pt=9)
dg.arrow(2.8, 7.1, 3.5, 7.1)
dg.arrow(6.0, 7.1, 6.7, 7.1)
dg.arrow(9.9, 7.1, 10.6, 7.1)
dg.arrow(11.8, 6.3, 11.8, 4.8)
R.diagram(dg, "arch", "Mô hình tổng quát của hệ thống phát hiện gian lận thời gian thực")
P("Các thành phần của luồng thời gian thực:")
BL([
    "**Nguồn giao dịch:** một chương trình giả lập (producer) phát lại các giao dịch của tập kiểm tra theo đúng thứ tự thời gian, ở tốc độ "
    "điều chỉnh được, dưới dạng bản tin JSON. Mỗi bản tin mang thêm thời điểm gửi để đo độ trễ.",
    "**Apache Kafka:** topic `transactions` có 6 partition. Khóa của bản tin là số thẻ, nên mọi giao dịch của một thẻ nằm trên cùng một "
    "partition và giữ đúng thứ tự.",
    "**Spark Structured Streaming:** với mỗi micro-batch, hệ thống cập nhật lịch sử của các thẻ có giao dịch và tính 15 đặc trưng hành vi, "
    "tính 22 đặc trưng cơ bản, rồi chấm điểm bằng XGBoost.",
    "**Đầu ra:** giao dịch có điểm từ ngưỡng trở lên được gửi vào topic `alerts` của Kafka; mọi giao dịch đã chấm điểm được ghi ra tệp Parquet.",
    "**Bảng theo dõi:** ứng dụng Streamlit đọc kết quả, hiển thị số giao dịch đã xử lý, số cảnh báo, thông lượng, độ trễ và danh sách cảnh "
    "báo mới nhất, tự làm mới mỗi 2 giây.",
])
P("Luồng huấn luyện dùng Spark để tính cùng bộ đặc trưng trên dữ liệu lịch sử, huấn luyện và so sánh sáu mô hình, rồi chọn ngưỡng cảnh "
  "báo trên tập validation. Mô hình tốt nhất và ngưỡng được nạp vào luồng thời gian thực khi khởi động.")
HD(2, "1.3.2 Đặc trưng của mô hình đề xuất")
P("**a) Đặc trưng cơ bản.** Nhóm này gồm 22 đặc trưng tính từ chính giao dịch đang xét, không cần lịch sử ({tab:base}).")
R.table("base", "22 đặc trưng cơ bản", ["Đặc trưng", "Ý nghĩa và cách tính"], [
    ["`log_amt`", "ln(1 + số tiền giao dịch)"],
    ["`hour`, `dow`", "Giờ trong ngày (0–23) và thứ trong tuần của giao dịch"],
    ["`is_night`", "Bằng 1 nếu giao dịch xảy ra từ 22 giờ đến hết 3 giờ sáng"],
    ["`age`", "Tuổi của chủ thẻ tại thời điểm giao dịch"],
    ["`gender_m`", "Bằng 1 nếu chủ thẻ là nam"],
    ["`log_city_pop`", "ln(1 + dân số thành phố của chủ thẻ)"],
    ["`dist_km`", "Khoảng cách (km) giữa địa chỉ chủ thẻ và cửa hàng, tính theo công thức haversine"],
    ["`cat_*` (14 cột)", "Mã hóa one-hot của 14 nhóm hàng"],
], [4.0, 12.0], size=11)
P("**b) Đặc trưng hành vi.** Nhóm này gồm 15 đặc trưng mô tả hành vi gần đây của thẻ, tính từ các giao dịch trước đó của chính thẻ ấy "
  "trong bốn cửa sổ thời gian: 1 giờ, 24 giờ, 7 ngày và 30 ngày ({tab:behavior}). Gọi k là thẻ và t là thời điểm (tính bằng giây) của "
  "giao dịch, số giao dịch của thẻ trong cửa sổ w giây trước giao dịch i được định nghĩa theo công thức {eq:cnt}.")
R.equation("cnt", msub(mr("c"), mr("w")) + mparen(mr("i")) + mr(" = ")
           + mparen(mparen(mr("j : ") + msub(mr("k"), mr("j")) + mr(" = ") + msub(mr("k"), mr("i")) + mr(",   ") + msub(mr("t"), mr("i"))
                           + mr(" − w ≤ ") + msub(mr("t"), mr("j")) + mr(" ≤ ") + msub(mr("t"), mr("i")) + mr(" − 1"), "{", "}"), "|", "|"))
P("Cận trên là thời điểm giao dịch trừ 1 giây, nên một giao dịch chỉ nhìn thấy những giao dịch xảy ra trước nó. Điều này bảo đảm đặc "
  "trưng không chứa thông tin tương lai và tính lại được y hệt trong luồng thời gian thực. Gọi a là số tiền giao dịch, μ và σ là trung "
  "bình và độ lệch chuẩn số tiền của thẻ trong 30 ngày trước. Hai đặc trưng đo mức bất thường của số tiền được tính theo công thức {eq:ratio}.")
R.equation("ratio", msub(mr("r"), mr("i")) + mr(" = ") + mfrac(msub(mr("a"), mr("i")), msub(mr("μ"), mr("i"))) + mr(" ,        ")
           + msub(mr("z"), mr("i")) + mr(" = ") + mfrac(msub(mr("a"), mr("i")) + mr(" − ") + msub(mr("μ"), mr("i")), msub(mr("σ"), mr("i")) + mr(" + 1")))
P("Mẫu số của z được cộng 1 để tránh chia cho số rất nhỏ khi thẻ mới có ít giao dịch. Khi thẻ chưa có giao dịch nào trong 30 ngày, trung "
  "bình và giá trị lớn nhất được lấy bằng chính số tiền hiện tại, nên hai tỷ số bằng 1 và z bằng 0.")
R.table("behavior", "15 đặc trưng hành vi của thẻ", ["Đặc trưng", "Ý nghĩa (chỉ tính trên các giao dịch trước đó của cùng thẻ)"], [
    ["`cnt_1h`, `cnt_24h`, `cnt_7d`, `cnt_30d`", "Số giao dịch trong 1 giờ, 24 giờ, 7 ngày, 30 ngày trước"],
    ["`amt_sum_24h`", "Tổng số tiền trong 24 giờ trước"],
    ["`amt_mean_30d`, `amt_std_30d`, `amt_max_30d`", "Trung bình, độ lệch chuẩn, giá trị lớn nhất của số tiền trong 30 ngày trước"],
    ["`amt_ratio_mean_30d`", "Số tiền hiện tại chia cho trung bình 30 ngày"],
    ["`amt_z_30d`", "Độ lệch của số tiền hiện tại so với trung bình 30 ngày, tính theo độ lệch chuẩn"],
    ["`amt_ratio_max_30d`", "Số tiền hiện tại chia cho giá trị lớn nhất trong 30 ngày"],
    ["`log_secs_since_prev`", "ln(1 + số giây kể từ giao dịch liền trước), giới hạn ở 30 ngày"],
    ["`night_frac_30d`", "Tỷ lệ giao dịch ban đêm trong 30 ngày trước"],
    ["`cat_cnt_30d`, `merch_cnt_30d`", "Số giao dịch cùng nhóm hàng, cùng cửa hàng trong 30 ngày trước"],
], [5.6, 10.4], size=11)
P("Nhãn gian lận của các giao dịch trong quá khứ không được dùng làm đặc trưng. Trong thực tế nhãn chỉ có sau khi điều tra, thường trễ "
  "nhiều ngày [@dalpozzolo], nên một đặc trưng dùng nhãn tức thời sẽ cho kết quả đẹp khi thử nghiệm nhưng không dùng được khi vận hành.")
P("**c) Trạng thái trong luồng.** Để tính đặc trưng hành vi, luồng phải nhớ lịch sử 30 ngày của từng thẻ. Mỗi giao dịch trong lịch sử "
  "được lưu bằng 25 byte: thời điểm, số tiền, cờ ban đêm, và mã CRC32 của tên nhóm hàng và tên cửa hàng. Sau mỗi micro-batch, các giao "
  "dịch cũ hơn 30 ngày bị loại khỏi lịch sử. Trạng thái do Spark quản lý và được ghi vào checkpoint, nên khi khởi động lại luồng tiếp tục "
  "từ đúng chỗ đã dừng. Khi luồng bắt đầu, lịch sử của mỗi thẻ được khởi tạo từ 30 ngày cuối của dữ liệu lịch sử, để giao dịch đầu tiên "
  "cũng có đủ ngữ cảnh.")
P("Spark gọi hàm Python cập nhật trạng thái một lần cho mỗi khóa trong mỗi micro-batch, và mỗi lần gọi có chi phí cố định. Vì vậy các thẻ "
  "được gom vào 64 ngăn theo mã băm của số thẻ, và khóa trạng thái là ngăn chứ không phải thẻ. Trạng thái của một ngăn là từ điển ánh xạ "
  "số thẻ sang lịch sử của thẻ. Mỗi thẻ luôn rơi vào cùng một ngăn nên kết quả không đổi, còn số lần gọi hàm giảm từ gần 1.000 xuống 64 "
  "lần mỗi micro-batch.")
P("**d) Mô hình chấm điểm.** Mô hình được chọn là XGBoost [@xgboost], một tập hợp K cây hồi quy. Điểm rủi ro của giao dịch có vectơ đặc "
  "trưng x là tổng đầu ra của các cây, đưa qua hàm sigmoid {eq:pred}.")
R.equation("pred", msub(mr("ŷ"), mr("i")) + mr(" = σ") + mparen(msum(mr("k = 1"), mr("K"), msub(mr("f"), mr("k")) + mparen(msub(mr("x"), mr("i")))))
           + mr(" ,        σ") + mparen(mr("u")) + mr(" = ") + mfrac(mr("1"), mr("1 + ") + msup(mr("e"), mr("−u"))))
P("Các cây được học lần lượt để giảm hàm mục tiêu {eq:obj}, gồm hàm mất mát logistic l có trọng số và thành phần phạt độ phức tạp Ω của "
  "từng cây.")
R.equation("obj", mr("L = ") + msum(mr("i"), "", msub(mr("c"), mr("i")) + mr(" l") + mparen(msub(mr("y"), mr("i")) + mr(", ") + msub(mr("ŷ"), mr("i"))))
           + mr(" + ") + msum(mr("k"), "", mr("Ω") + mparen(msub(mr("f"), mr("k")))))
P("Trọng số c của giao dịch gian lận bằng tỷ lệ giữa số giao dịch hợp lệ và số giao dịch gian lận trong tập huấn luyện, tức 170,4; trọng "
  "số của giao dịch hợp lệ bằng 1. Cách này buộc mô hình coi trọng lớp thiểu số mà không cần thay đổi dữ liệu. Số cây được chọn bằng dừng "
  "sớm trên tập validation. Giao dịch bị cảnh báo khi điểm của nó từ ngưỡng τ trở lên, với τ được chọn để F1 trên tập validation lớn nhất "
  "{eq:tau}.")
R.equation("tau", msup(mr("τ"), mr("∗")) + mr(" = ") + mfunc_lim("arg max", mr("τ"), msub(mr("F1", plain=True), mr("val", plain=True)) + mparen(mr("τ"))))
P("**e) Xử lý một micro-batch.** Mỗi micro-batch đi qua năm bước:")
R.numbered([
    "Đọc các bản tin JSON mới từ topic `transactions`.",
    "Gom giao dịch theo ngăn trạng thái; với mỗi thẻ, nối giao dịch mới vào lịch sử, tính 15 đặc trưng hành vi và cập nhật lịch sử.",
    "Tính 22 đặc trưng cơ bản bằng chính các biểu thức Spark đã dùng khi huấn luyện.",
    "Chấm điểm cả lô bằng XGBoost và so điểm với ngưỡng.",
    "Gửi các giao dịch bị cảnh báo vào topic `alerts`, sau đó ghi toàn bộ kết quả ra Parquet. Cảnh báo được gửi trước vì đây là đầu ra cần "
    "nhanh nhất.",
])
P("**f) Tính nhất quán và chịu lỗi.** Đặc trưng cơ bản dùng chung một hàm Spark cho cả hai luồng. Đặc trưng hành vi có hai bản cài đặt, "
  "bằng cửa sổ Spark khi huấn luyện và bằng trạng thái khi vận hành, nên đồ án kiểm chứng sự trùng khớp của chúng bằng cách đối chiếu "
  "từng giao dịch (mục 1.5.8). Về chịu lỗi, vị trí đã đọc trong Kafka và trạng thái của các thẻ được ghi vào checkpoint sau mỗi micro-batch. "
  "Nếu job dừng đột ngột, batch đang dở được xử lý lại khi chạy tiếp, nên kết quả được bảo đảm ít nhất một lần (at-least-once): không mất "
  "giao dịch nhưng có thể có bản ghi trùng. Mục 1.5.8 kiểm chứng điều này bằng thí nghiệm.")

# ---------------------------------------------------------------- 1.4
HD(1, "1.4 Thực nghiệm")
HD(2, "1.4.1 Dữ liệu")
P("Đồ án dùng bộ dữ liệu *Credit Card Transactions Fraud Detection Dataset* công bố trên Kaggle [@sparkov]. Đây là dữ liệu giả lập, sinh "
  "bằng công cụ Sparkov Data Generation, mô phỏng giao dịch thẻ tín dụng của khoảng 1.000 khách hàng tại Mỹ trong hai năm 2019 và 2020. "
  "Dữ liệu giả lập không chứa thông tin cá nhân thật nên dùng được cho học tập. Bộ này được chọn vì có thời điểm giao dịch và số thẻ, là "
  "hai thông tin bắt buộc để phát lại giao dịch theo thứ tự thời gian và tính đặc trưng hành vi theo thẻ.")
P(f"Dữ liệu gồm hai tệp CSV, tổng cộng {vn(TOT['rows'])} giao dịch với 22 cột. {{tab:columns}} mô tả các cột được dùng và {{tab:stats}} "
  "nêu các thống kê chính.")
R.table("columns", "Các cột dữ liệu được sử dụng", ["Cột", "Kiểu", "Mô tả"], [
    ["`trans_date_trans_time`, `unix_time`", "Thời gian", "Thời điểm giao dịch"],
    ["`cc_num`", "Số nguyên", "Số thẻ, dùng làm khóa để gom giao dịch theo thẻ"],
    ["`merchant`, `category`", "Chuỗi", "Cửa hàng và nhóm hàng (14 nhóm)"],
    ["`amt`", "Số thực", "Số tiền giao dịch (USD)"],
    ["`gender`, `dob`, `city_pop`", "Chuỗi, ngày, số nguyên", "Giới tính, ngày sinh của chủ thẻ, dân số thành phố"],
    ["`lat`, `long`, `merch_lat`, `merch_long`", "Số thực", "Tọa độ của chủ thẻ và của cửa hàng"],
    ["`trans_num`", "Chuỗi", "Mã giao dịch duy nhất, dùng để đối chiếu kết quả"],
    ["`is_fraud`", "0 hoặc 1", "Nhãn: 1 là giao dịch gian lận"],
], [5.6, 3.4, 7.0], size=11)
R.table("stats", "Thống kê bộ dữ liệu", ["Chỉ số", "Giá trị"], [
    ["Tổng số giao dịch", vn(TOT["rows"])],
    ["Số giao dịch gian lận", f"{vn(TOT['fraud'])} ({vn(TOT['fraud_rate_pct'], 2)}%), tức cứ {vn(TOT['imbalance_ratio'])} giao dịch hợp lệ có 1 gian lận"],
    ["Khoảng thời gian", "01/01/2019 đến 31/12/2020"],
    ["Số thẻ, cửa hàng, nhóm hàng", f"{vn(EDA['distinct']['cards'])} thẻ, {vn(EDA['distinct']['merchants'])} cửa hàng, {EDA['distinct']['categories']} nhóm hàng"],
    ["Số giao dịch mỗi thẻ", f"Trung vị {vn(EDA['tx_per_card']['median'])}; nhỏ nhất {EDA['tx_per_card']['min']}; lớn nhất {vn(EDA['tx_per_card']['max'])}"],
    ["Chất lượng", "Không có giá trị thiếu; không có mã giao dịch trùng; cột `unix_time` lệch 1 ngày ở một đoạn (đã sửa, mục 1.4.2)"],
    ["Số tiền trung vị", f"Giao dịch hợp lệ {vn(EDA['by_class']['0']['median'], 2)} USD; giao dịch gian lận {vn(EDA['by_class']['1']['median'], 2)} USD"],
], [5.0, 11.0], size=11)
P("Phân tích khám phá dữ liệu cho bốn phát hiện ảnh hưởng trực tiếp đến thiết kế.")
P(f"*Thứ nhất, dữ liệu mất cân bằng rất mạnh* ({{fig:balance}}). Một mô hình luôn trả lời “hợp lệ” đã đạt Accuracy "
  f"{vn(100 - float(TOT['fraud_rate_pct']), 2)}%, nên Accuracy không dùng được để so sánh mô hình.")
R.figure(str(FIG / "eda_01_class_balance.png"), "balance", "Phân bố nhãn của bộ dữ liệu", 14.0)
P(f"*Thứ hai, gian lận tập trung vào ban đêm* ({{fig:hour}}). {vn(EDA['night_22h_03h']['share_of_fraud_pct'], 1)}% giao dịch gian lận xảy "
  f"ra từ 22 giờ đến hết 3 giờ sáng, trong khi khung giờ này chỉ chiếm {vn(EDA['night_22h_03h']['share_of_all_tx_pct'], 1)}% tổng số giao dịch.")
R.figure(str(FIG / "eda_02_by_hour.png"), "hour", "Số giao dịch và tỷ lệ gian lận theo giờ trong ngày", 14.0)
P(f"*Thứ ba, số tiền là tín hiệu mạnh* ({{fig:amount}}). Giao dịch gian lận tập trung ở vài khoảng tiền, đặc biệt từ 250 đến 1.400 USD. "
  f"Tỷ lệ gian lận là {vn(EDA['by_amt_bin']['e.250-500']['rate_pct'], 1)}% trong khoảng 250–500 USD và khoảng "
  f"{vn(EDA['by_amt_bin']['f.500-1000']['rate_pct'], 0)}–{vn(EDA['by_amt_bin']['g.>=1000']['rate_pct'], 0)}% từ 500 USD trở lên, nhưng chỉ {vn(EDA['by_amt_bin']['c.50-100']['rate_pct'], 3)}% "
  "trong khoảng 50–100 USD. Quan hệ này không đơn điệu, nên mô hình tuyến tính khó nắm bắt.")
R.figure(str(FIG / "eda_04_amount.png"), "amount", "Phân bố số tiền giao dịch theo lớp", 13.0)
P(f"*Thứ tư, tỷ lệ gian lận khác nhau giữa các nhóm hàng* ({{fig:category}}): cao nhất ở mua sắm trực tuyến "
  f"({vn(EDA['by_category']['shopping_net']['rate_pct'], 2)}%) và thấp nhất ở nhóm sức khỏe và nhà cửa "
  f"({vn(EDA['by_category']['home']['rate_pct'], 2)}%).")
R.figure(str(FIG / "eda_03_by_category.png"), "category", "Tỷ lệ gian lận theo nhóm hàng", 12.5)
P(f"Ngoài ra, khoảng cách giữa chủ thẻ và cửa hàng gần như không phân biệt được hai lớp: trung vị là "
  f"{vn(EDA['by_class']['1']['dist_median_km'], 1)} km với giao dịch gian lận và {vn(EDA['by_class']['0']['dist_median_km'], 1)} km với giao "
  f"dịch hợp lệ. Trong {vn(EDA['distinct']['cards'])} thẻ có tới {vn(EDA['distinct']['cards_with_fraud'])} thẻ từng bị gian lận, nên không "
  "thể đánh giá theo kiểu giữ riêng một số thẻ chưa từng thấy; chia theo thời gian là cách phù hợp. Tỷ lệ gian lận theo tháng dao động từ "
  f"{vn(EDA['by_month_range']['rate_min_pct'], 2)}% đến {vn(EDA['by_month_range']['rate_max_pct'], 2)}%, cho thấy phân bố thay đổi theo thời gian.")
HD(2, "1.4.2 Xử lý dữ liệu")
P("Dữ liệu cần được tiền xử lý vì ba lý do. Tệp CSV không mang kiểu dữ liệu và đọc chậm. Các cột thô, như ngày sinh hay tọa độ, chưa phải "
  "là đặc trưng mô hình dùng được. Và phải tách dữ liệu sao cho việc đánh giá phản ánh đúng điều kiện vận hành. Các bước xử lý:")
R.numbered([
    "**Chuyển sang Parquet:** Spark đọc CSV với lược đồ khai báo tường minh ở chế độ dừng ngay khi gặp dòng sai định dạng, rồi ghi ra "
    "Parquet. Mọi bước sau đọc từ Parquet.",
    "**Kiểm tra chất lượng:** đếm giá trị thiếu, mã giao dịch trùng và thời điểm không đọc được. Cả ba đều bằng 0 nên không phải loại bỏ "
    "hay điền dữ liệu.",
    "**Sửa thời điểm giao dịch:** đối chiếu cột `unix_time` với cột thời gian giao dịch cho thấy hai mức lệch khác nhau đúng 1 ngày: "
    "924.311 giao dịch từ 28/02/2019 đến 28/02/2020 lệch 2.556 ngày, phần còn lại lệch 2.557 ngày. Có vẻ bộ sinh dữ liệu lùi ngày giao dịch "
    "7 năm theo lịch và vướng năm nhuận. Nếu dùng nguyên cột này, trục thời gian bị nhảy 1 ngày quanh 01/03/2019 và chồng 1 ngày quanh "
    "29/02/2020, làm sai các cửa sổ 1 giờ đến 30 ngày. Đồ án tính lại thời điểm (giây) từ cột thời gian giao dịch. Tập kiểm tra và 30 ngày "
    "trước nó nằm trọn trong một mức lệch nên không bị ảnh hưởng, nhưng tập huấn luyện và vài ngày đầu của tập validation thì có.",
    "**Chia theo thời gian:** dữ liệu gốc đã tách sẵn tập kiểm tra từ ngày 21/06/2020. Đồ án tách thêm ba tháng cuối của phần còn lại làm "
    "tập validation, dùng để dừng sớm và chọn ngưỡng ({tab:split}). Mô hình vì thế luôn được đánh giá trên các giao dịch xảy ra sau dữ "
    "liệu huấn luyện.",
    "**Tạo đặc trưng:** Spark tính 22 đặc trưng cơ bản và 15 đặc trưng hành vi bằng hàm cửa sổ trên toàn bộ dữ liệu, mất khoảng 35 giây.",
    "**Xử lý mất cân bằng:** các mô hình có giám sát dùng trọng số lớp. Hai cách lấy mẫu lại, SMOTE và giảm mẫu lớp đa số, được thử riêng "
    "để so sánh (mục 1.5.4) và chỉ áp dụng trên tập huấn luyện.",
    "**Chuẩn hóa:** chỉ Logistic Regression cần chuẩn hóa đặc trưng; các mô hình cây không cần.",
])
R.table("split", "Chia dữ liệu theo thời gian", ["Tập", "Khoảng thời gian", "Số giao dịch", "Số gian lận", "Tỷ lệ gian lận"], [
    ["Huấn luyện", "01/01/2019 – 20/03/2020", "1.070.966", "6.250", "0,584%"],
    ["Validation", "21/03/2020 – 21/06/2020", "225.709", "1.256", "0,556%"],
    ["Kiểm tra", "21/06/2020 – 31/12/2020", vn(SPL["test"]["rows"]), vn(SPL["test"]["fraud"]), f"{vn(SPL['test']['fraud_rate_pct'], 3)}%"],
], [2.6, 5.0, 3.0, 2.6, 2.8], ["l", "c", "r", "r", "r"], size=11)
HD(2, "1.4.3 Công nghệ sử dụng")
P("Ngôn ngữ lập trình là Python 3.11. Phần dữ liệu lớn dùng Apache Spark 3.5.3 (Spark SQL, MLlib, Structured Streaming qua PySpark) và "
  "Apache Kafka 3.8. Phần học máy dùng XGBoost 2.1, LightGBM 4.7, scikit-learn 1.5 và imbalanced-learn 0.12. Biểu đồ vẽ bằng Matplotlib; "
  "bảng theo dõi viết bằng Streamlit. Toàn bộ hệ thống chạy bằng Docker Compose với ba container (Kafka, ứng dụng Spark, bảng theo dõi) "
  "trên một máy tính có CPU Intel Core i5-11400H (6 nhân vật lý, 12 luồng) và 16 GB RAM, trong đó Docker được cấp 8 GB.")
HD(2, "1.4.4 Cách đánh giá")
P("**Chất lượng phát hiện.** Coi giao dịch gian lận là lớp dương. Từ bốn đại lượng TP, FP, FN, TN, Precision cho biết trong các cảnh báo "
  "có bao nhiêu phần là gian lận thật {eq:precision}, còn Recall cho biết trong các giao dịch gian lận có bao nhiêu phần được cảnh báo "
  "{eq:recall}.")
R.equation("precision", mr("Precision", plain=True) + mr(" = ") + mfrac(mr("TP", plain=True), mr("TP + FP", plain=True)))
R.equation("recall", mr("Recall", plain=True) + mr(" = ") + mfrac(mr("TP", plain=True), mr("TP + FN", plain=True)))
P("F1 là trung bình điều hòa của hai độ đo trên {eq:f1}.")
R.equation("f1", mr("F1", plain=True) + mr(" = ") + mfrac(mr("2 × Precision × Recall", plain=True), mr("Precision + Recall", plain=True)))
P("Ba độ đo trên phụ thuộc vào ngưỡng. Để so sánh mô hình không phụ thuộc ngưỡng, đồ án dùng PR-AUC, diện tích dưới đường cong "
  "Precision–Recall, tính theo cách Average Precision {eq:ap}, trong đó P và R ở vị trí n là Precision và Recall tại ngưỡng thứ n khi "
  "duyệt các ngưỡng theo điểm giảm dần.")
R.equation("ap", mr("PR-AUC", plain=True) + mr(" = ") + msum(mr("n"), "", mparen(msub(mr("R"), mr("n")) + mr(" − ") + msub(mr("R"), mr("n − 1"))) + msub(mr("P"), mr("n"))))
P("PR-AUC được chọn làm độ đo chính vì trên dữ liệu mất cân bằng nó phản ánh chất lượng tốt hơn ROC-AUC [@saito]. ROC-AUC và Accuracy vẫn "
  "được báo cáo để đối chiếu. Ngưỡng của mỗi mô hình được chọn trên tập validation theo công thức {eq:tau}, sau đó Precision, Recall và F1 "
  "được đo trên tập kiểm tra.")
P("**Hiệu năng hệ thống.** Độ trễ của giao dịch i là khoảng thời gian từ lúc producer gửi đến lúc luồng chấm điểm xong {eq:lat_eq}. Đồ "
  "án báo cáo trung vị (p50) và các phân vị 95, 99 của độ trễ, vì giá trị trung bình che mất các giao dịch chậm.")
R.equation("lat_eq", msub(mr("L"), mr("i")) + mr(" = ") + msup(msub(mr("t"), mr("i")), mr("xong", plain=True)) + mr(" − ") + msup(msub(mr("t"), mr("i")), mr("gửi", plain=True)))
P("Thông lượng là số giao dịch xử lý được trong một đơn vị thời gian {eq:throughput}, với N là số giao dịch đã xử lý trong khoảng thời "
  "gian đo từ t đầu đến t cuối.")
R.equation("throughput", mr("Thông lượng", plain=True) + mr(" = ") + mfrac(mr("N"), msub(mr("t"), mr("cuối", plain=True)) + mr(" − ") + msub(mr("t"), mr("đầu", plain=True))))
P("Với mỗi tốc độ gửi, luồng chạy 70 giây; 10 giây đầu là giai đoạn khởi động và bị loại khỏi thống kê. Ngoài độ trễ chấm điểm, đồ án đo "
  "thêm độ trễ cảnh báo: khoảng thời gian từ lúc gửi đến lúc bản tin cảnh báo được ghi vào Kafka.")
P("**Tính nhất quán.** Kết quả của luồng được đối chiếu với kết quả ngoại tuyến theo mã giao dịch: số giao dịch vào và ra, từng đặc trưng "
  "hành vi, điểm của mô hình và quyết định cảnh báo.")

# ---------------------------------------------------------------- 1.5
HD(1, "1.5 Kết quả đạt được")
HD(2, "1.5.1 Tham số thực nghiệm")
P("{tab:params} liệt kê tham số của sáu mô hình. Mọi mô hình dùng chung hạt giống ngẫu nhiên 42. {tab:sysparams} liệt kê cấu hình của "
  "luồng thời gian thực.")
R.table("params", "Tham số của các mô hình", ["Mô hình", "Tham số"], [
    ["Isolation Forest", "200 cây; mỗi cây dùng 4.096 mẫu; không dùng nhãn"],
    ["Logistic Regression (Spark MLlib)", "Tối đa 100 vòng lặp; hệ số phạt 0,001; đặc trưng được chuẩn hóa; có trọng số lớp"],
    ["Random Forest (Spark MLlib)", "60 cây; độ sâu tối đa 12; mỗi cây dùng 50% dữ liệu; có trọng số lớp"],
    ["GBT (Spark MLlib)", "80 vòng; độ sâu tối đa 5; tốc độ học 0,1; mỗi vòng dùng 80% dữ liệu; có trọng số lớp"],
    ["LightGBM", f"Tối đa 2.000 cây; tốc độ học 0,05; 63 lá mỗi cây; lấy mẫu 80% dòng và 80% cột; dừng sớm sau 100 vòng không cải thiện (dừng ở {vn(LGB_ITER)} cây); có trọng số lớp"],
    ["XGBoost", f"Tối đa 2.000 cây; tốc độ học 0,05; độ sâu tối đa 8; lấy mẫu 80% dòng và 80% cột; dừng sớm sau 100 vòng không cải thiện (dùng {vn(XGB_ITER + 1)} cây); có trọng số lớp"],
], [5.0, 11.0], size=11)
R.table("sysparams", "Cấu hình của luồng thời gian thực", ["Thành phần", "Cấu hình"], [
    ["Kafka", "Một broker; topic `transactions` 6 partition, khóa là số thẻ; topic `alerts` 1 partition"],
    ["Spark", "Chế độ cục bộ dùng 12 luồng; bộ nhớ driver 4 GB"],
    ["Trạng thái", "64 ngăn trên 4 partition; lịch sử 30 ngày mỗi thẻ; lưu trên đĩa cùng checkpoint"],
    ["Micro-batch", "Chạy nối tiếp: batch kế tiếp bắt đầu ngay khi batch trước xong"],
    ["Mô hình", f"XGBoost với 37 đặc trưng; ngưỡng cảnh báo {vn(THRESHOLD, 4)}"],
], [3.4, 12.6], size=11)
HD(2, "1.5.2 So sánh các mô hình")
P(f"{{tab:models}} trình bày kết quả của sáu mô hình trên tập kiểm tra, mỗi mô hình với hai bộ đặc trưng: chỉ đặc trưng cơ bản, và đầy đủ "
  f"37 đặc trưng. Tập kiểm tra có {vn(SPL['test']['rows'])} giao dịch, trong đó {vn(SPL['test']['fraud'])} giao dịch gian lận.")
rows = []
for name in ORDER:
    for fs, label in (("base", "Cơ bản"), ("full", "Đầy đủ")):
        r = MODELS[(name, fs)]
        rows.append([name, label, vn(r["pr_auc"], 3), vn(r["roc_auc"], 3), vn(r["precision"], 3), vn(r["recall"], 3), vn(r["f1"], 3), vn(r["train_seconds"], 0)])
R.table("models", "Kết quả của các mô hình trên tập kiểm tra", ["Mô hình", "Đặc trưng", "PR-AUC", "ROC-AUC", "Precision", "Recall", "F1", "Huấn luyện (giây)"],
        rows, [4.5, 1.8, 1.5, 1.7, 1.7, 1.4, 1.2, 2.2], ["l", "c", "c", "c", "c", "c", "c", "c"], size=10, bold_rows=(11,))
_val_note = (f"Mô hình này cũng đứng đầu trên tập validation (PR-AUC {vn(RUNS[('XGBoost', 'full')]['val_pr_auc'], 3)}), nên việc chọn nó "
             "không dựa vào tập kiểm tra. " if (VAL_BEST["model"], VAL_BEST["feature_set"]) == ("XGBoost", "full") else "")
P(f"XGBoost với đầy đủ đặc trưng cho kết quả tốt nhất: PR-AUC {m('XGBoost', 'full', 'pr_auc')}, Precision {m('XGBoost', 'full', 'precision')}, "
  f"Recall {m('XGBoost', 'full', 'recall')}, F1 {m('XGBoost', 'full', 'f1')}. {_val_note}LightGBM đứng thứ hai với PR-AUC "
  f"{m('LightGBM', 'full', 'pr_auc')}; mục 1.5.5 xét xem khoảng cách này có lớn hơn mức dao động giữa các lần chạy hay không. Hai mô hình "
  "cây của Spark MLlib đứng sau, còn Logistic Regression và Isolation Forest kém xa. {fig:prauc} so sánh PR-AUC của các mô hình và "
  "{fig:prcurve} vẽ đường cong Precision–Recall.")
R.figure(str(FIG / "model_01_pr_auc.png"), "prauc", "PR-AUC trên tập kiểm tra theo mô hình và bộ đặc trưng", 15.0)
R.figure(str(FIG / "model_03_pr_curves.png"), "prcurve", "Đường cong Precision–Recall của các mô hình trên tập kiểm tra", 15.5)
acc_min = min(float(r["accuracy"]) for r in MODELS.values())
P(f"Một điểm đáng chú ý là Accuracy của mọi mô hình đều từ {vn(acc_min, 3)} trở lên, kể cả Isolation Forest có F1 chỉ "
  f"{m('Isolation Forest', 'full', 'f1')}. ROC-AUC cũng nằm trong khoảng hẹp từ {vn(min(float(r['roc_auc']) for r in MODELS.values()), 3)} đến "
  f"{vn(max(float(r['roc_auc']) for r in MODELS.values()), 3)}, trong khi PR-AUC trải từ {vn(min(float(r['pr_auc']) for r in MODELS.values()), 3)} đến "
  f"{vn(max(float(r['pr_auc']) for r in MODELS.values()), 3)}. Điều này xác nhận nhận định ở mục 1.4.4: trên dữ liệu mất cân bằng, PR-AUC "
  "phân biệt các mô hình tốt hơn hẳn.")
HD(2, "1.5.3 Tác dụng của đặc trưng hành vi")
P(f"Đặc trưng hành vi cải thiện cả sáu mô hình. PR-AUC tăng {vn(gain('XGBoost'), 3)} với XGBoost, {vn(gain('LightGBM'), 3)} với LightGBM, "
  f"{vn(gain('GBT (Spark)'), 3)} với GBT, {vn(gain('Random Forest (Spark)'), 3)} với Random Forest, {vn(gain('Logistic Regression (Spark)'), 3)} "
  f"với Logistic Regression và {vn(gain('Isolation Forest'), 3)} với Isolation Forest. Với XGBoost, bản chỉ dùng đặc trưng cơ bản phát hiện "
  f"{vn(XB['tp'])} giao dịch gian lận, có {vn(XB['fp'])} cảnh báo sai và bỏ sót {vn(XB['fn'])}; bản đầy đủ phát hiện {vn(XF['tp'])}, chỉ có "
  f"{vn(XF['fp'])} cảnh báo sai và bỏ sót {vn(XF['fn'])} ({{fig:confusion}}). Số gian lận bị bỏ sót giảm "
  f"{vn(100 * (1 - int(XF['fn']) / int(XB['fn'])))}%, đồng thời số cảnh báo sai giảm {vn(100 * (1 - int(XF['fp']) / int(XB['fp'])))}%.")
R.figure(str(FIG / "model_05_confusion.png"), "confusion", "Ma trận nhầm lẫn của XGBoost với đầy đủ đặc trưng trên tập kiểm tra", 8.0)
P("{fig:importance} cho thấy 15 đặc trưng quan trọng nhất của LightGBM. Số tiền giao dịch đứng đầu, tiếp theo là tổng số tiền thẻ đã tiêu "
  f"trong 24 giờ trước. Nhóm đặc trưng hành vi chiếm {vn(BEH_SHARE, 1)}% tổng mức đóng góp (gain) của mô hình.")
R.figure(str(FIG / "model_04_importance.png"), "importance", "15 đặc trưng quan trọng nhất của LightGBM", 12.5)
HD(2, "1.5.4 Xử lý mất cân bằng")
P("{tab:imbalance} so sánh bốn cách xử lý mất cân bằng trên cùng mô hình LightGBM với đầy đủ đặc trưng.")
imb_rows = [[r["model"], vn(r["pr_auc"], 3), vn(r["precision"], 3), vn(r["recall"], 3), vn(r["f1"], 3), vn(r["train_rows"]), vn(r["train_pos"])] for r in IMB]
R.table("imbalance", "Các cách xử lý mất cân bằng (LightGBM, đầy đủ đặc trưng)",
        ["Cách xử lý", "PR-AUC", "Precision", "Recall", "F1", "Số dòng huấn luyện", "Trong đó gian lận"], imb_rows,
        [3.6, 1.7, 1.8, 1.6, 1.4, 3.1, 2.8], ["l", "c", "c", "c", "c", "r", "r"], size=11)
pr = [float(r["pr_auc"]) for r in IMB]
_lg = [r["pr_auc"] for r in SEED_RUNS if r["model"] == "LightGBM" and r["feature_set"] == "full"]
P(f"Bốn cách cho kết quả khá gần nhau ({{fig:imbalance_fig}}): PR-AUC từ {vn(min(pr), 3)} đến {vn(max(pr), 3)}. SMOTE đứng đầu, nhưng "
  f"khoảng chênh này cùng cỡ với dao động của chính LightGBM khi chỉ đổi hạt giống ngẫu nhiên (PR-AUC từ {vn(min(_lg), 3)} đến "
  f"{vn(max(_lg), 3)}, mục 1.5.5), và mỗi cách xử lý mới chạy một lần, nên chưa đủ cơ sở để kết luận SMOTE tốt hơn. Kết quả này cho thấy "
  "khi đặc trưng đã đủ mạnh, mô hình tăng cường gradient ít nhạy với cách xử lý mất cân bằng. Giảm mẫu lớp đa số có ưu điểm thực tế là "
  "tập huấn luyện nhỏ hơn khoảng 15 lần mà chất lượng gần như không đổi. SMOTE ở đây được áp dụng cả lên các cột nhận giá trị 0 hoặc 1 "
  "(nhóm hàng, ban đêm), tạo ra giá trị trung gian không có thật; biến thể SMOTENC dành cho dữ liệu hỗn hợp sẽ phù hợp hơn.")
R.figure(str(FIG / "model_06_imbalance.png"), "imbalance_fig", "PR-AUC và F1 của các cách xử lý mất cân bằng", 13.5)


# ---- 1.5.5 do on dinh qua nhieu lan chay
def ms(model, fs, metric, digits=3):
    r = SEEDS[(model, fs)]
    return f"{vn(r[metric + '_mean'], digits)} ± {vn(r[metric + '_std'], digits)}"


def sd(model, fs, metric):
    return float(SEEDS[(model, fs)][metric + "_std"])


def mean(model, fs, metric):
    return float(SEEDS[(model, fs)][metric + "_mean"])


HD(2, "1.5.5 Độ ổn định qua nhiều lần chạy")
n_seeds = int(float(SEEDS[("XGBoost", "full")]["runs"]))
P(f"Kết quả ở các mục trên đến từ một lần huấn luyện. Để biết chúng dao động bao nhiêu, XGBoost và LightGBM được huấn luyện lại {n_seeds} "
  "lần với các hạt giống ngẫu nhiên khác nhau (hạt giống quyết định các dòng và cột được lấy mẫu khi dựng từng cây), giữ nguyên dữ liệu, "
  "tham số và cách chọn ngưỡng. {tab:seeds} ghi giá trị trung bình ± độ lệch chuẩn.")
seed_rows = []
for model in ("XGBoost", "LightGBM"):
    for fs, label in (("full", "Đầy đủ"), ("base", "Cơ bản")):
        seed_rows.append([model, label, ms(model, fs, "pr_auc", 4), ms(model, fs, "precision"), ms(model, fs, "recall"), ms(model, fs, "f1")])
R.table("seeds", f"Kết quả trung bình ± độ lệch chuẩn qua {n_seeds} lần chạy trên tập kiểm tra",
        ["Mô hình", "Đặc trưng", "PR-AUC", "Precision", "Recall", "F1"], seed_rows,
        [2.3, 1.8, 3.4, 2.8, 2.8, 2.8], ["l", "c", "c", "c", "c", "c"], size=11)
gap = mean("XGBoost", "full", "pr_auc") - mean("LightGBM", "full", "pr_auc")
gain_x = mean("XGBoost", "full", "pr_auc") - mean("XGBoost", "base", "pr_auc")
gain_l = mean("LightGBM", "full", "pr_auc") - mean("LightGBM", "base", "pr_auc")
_px = {r["seed"]: r["pr_auc"] for r in SEED_RUNS if r["model"] == "XGBoost" and r["feature_set"] == "full"}
_pl = {r["seed"]: r["pr_auc"] for r in SEED_RUNS if r["model"] == "LightGBM" and r["feature_set"] == "full"}
_wins = sum(_px[s] > _pl[s] for s in _px)
_cmp = (f"XGBoost có PR-AUC cao hơn LightGBM ở {_wins}/{len(_px)} lần chạy (trung bình hơn {vn(gap, 3)}) và ổn định hơn (độ lệch chuẩn "
        f"{vn(sd('XGBoost', 'full', 'pr_auc'), 4)} so với {vn(sd('LightGBM', 'full', 'pr_auc'), 4)}). Tuy vậy F1 tại ngưỡng đã chọn của hai mô hình "
        f"gần như bằng nhau ({vn(mean('XGBoost', 'full', 'f1'), 3)} và {vn(mean('LightGBM', 'full', 'f1'), 3)}): khác biệt nằm ở cách xếp hạng điểm "
        "của các giao dịch khó, không làm thay đổi đáng kể số cảnh báo đúng và sai.")
P(f"{_cmp} Tác dụng của đặc trưng hành vi lớn hơn nhiều so với mức dao động: PR-AUC tăng trung bình {vn(gain_x, 3)} với "
  f"XGBoost và {vn(gain_l, 3)} với LightGBM, trong khi độ lệch chuẩn chỉ khoảng {vn(max(sd(mo, fs, 'pr_auc') for mo in ('XGBoost', 'LightGBM') for fs in ('full', 'base')), 3)}. "
  "Kết luận chính của đồ án vì thế không phụ thuộc vào một lần chạy may mắn. Các mô hình Spark MLlib và Isolation Forest cũng dao động "
  "khi thứ tự dữ liệu thay đổi (ví dụ GBT với đặc trưng cơ bản), nên chênh lệch nhỏ giữa chúng ở {tab:models} cần được đọc thận trọng.")

# ---- 1.5.6 cach chia du lieu va ket qua da cong bo
HD(2, "1.5.6 Ảnh hưởng của cách chia dữ liệu và so sánh với kết quả đã công bố")
P("Trên cùng bộ dữ liệu Sparkov, Shah và Sharma [@shah] công bố Precision tới 99,05% và Recall tới 99,81%, cao hơn rõ so với đồ án. Để hiểu "
  "chênh lệch này, cùng mô hình XGBoost với cùng 37 đặc trưng và cùng tham số được đánh giá theo ba cách chia dữ liệu ({tab:protocol}): "
  "(1) theo thời gian như đồ án; (2) ngẫu nhiên có phân tầng theo nhãn 70/15/15 trên toàn bộ 1,85 triệu giao dịch; (3) dùng SMOTE trên "
  "toàn bộ dữ liệu trước rồi mới chia ngẫu nhiên. Cách (3) là cách làm bị rò rỉ thông tin mà Kabane [@kabane] cảnh báo: mẫu gian lận tổng "
  "hợp sinh ra từ cùng một giao dịch thật rơi vào cả tập huấn luyện lẫn tập kiểm tra.")
proto_rows = []
for p in PROTO:
    proto_rows.append([p["protocol"].split(". ", 1)[1], f"{vn(p['test_rows'])} / {vn(p['test_fraud'])}", vn(p["pr_auc"], 3),
                       vn(p["precision"], 3), vn(p["recall"], 3), vn(p["f1"], 3)])
proto_rows.append(["Shah và Sharma, 2025 [@shah]: chia theo tỷ lệ, SMOTE, kiểm định chéo 10 lần", "không nêu", "không nêu", "tới 0,991",
                   "tới 0,998", "không nêu"])
R.table("protocol", "Ảnh hưởng của cách chia dữ liệu tới kết quả của XGBoost (tập kiểm tra) và kết quả đã công bố trên cùng bộ dữ liệu",
        ["Cách đánh giá", "Tập kiểm tra (giao dịch / gian lận)", "PR-AUC", "Precision", "Recall", "F1"], proto_rows,
        [5.0, 3.2, 1.8, 2.0, 2.0, 2.0], ["l", "c", "c", "c", "c", "c"], size=10)
p1, p2, p3 = PROTO
P(f"Chia ngẫu nhiên cho PR-AUC {vn(p2['pr_auc'], 3)} so với {vn(p1['pr_auc'], 3)} khi chia theo thời gian; dùng SMOTE trước khi chia đẩy "
  f"PR-AUC lên {vn(p3['pr_auc'], 3)} và F1 lên {vn(p3['f1'], 3)}. Như vậy cùng một mô hình có thể cho con số cao hơn hẳn chỉ do cách đánh "
  "giá. Chia ngẫu nhiên cho mô hình học từ các giao dịch xảy ra sau giao dịch cần dự đoán, và tập kiểm tra không phản ánh việc tỷ lệ gian "
  "lận thay đổi theo thời gian; SMOTE trước khi chia còn đưa các bản gần như sao chép của giao dịch gian lận vào tập kiểm tra. Đồ án giữ "
  "cách chia theo thời gian vì nó gần với điều kiện vận hành nhất: mô hình chỉ được học từ quá khứ và được đánh giá trên tương lai. Vì các "
  "nghiên cứu dùng cách đánh giá khác nhau, các con số trong {tab:protocol} không nên được xếp hạng trực tiếp với nhau.")

# ---- 1.5.7 phan tich loi
HD(2, "1.5.7 Phân tích lỗi")
E = ERR
pm, pc, pf = E["profile_missed_fraud"], E["profile_caught_fraud"], E["profile_false_alarm"]
P(f"Phần này phân tích kết quả của XGBoost (37 đặc trưng) trên tập kiểm tra. Xét theo giá trị tiền, các giao dịch gian lận có tổng "
  f"{vn(E['fraud_amount_total'])} USD; mô hình chặn được {vn(E['fraud_amount_caught'])} USD, tức {vn(E['fraud_amount_caught_pct'], 1)}% giá "
  f"trị gian lận, cao hơn tỷ lệ theo số giao dịch ({vn(E['recall_count_pct'], 1)}%) vì các giao dịch bị bỏ sót phần lớn có giá trị nhỏ. "
  f"Đổi lại, {vn(E['fp'])} giao dịch hợp lệ bị cảnh báo nhầm, tổng cộng {vn(E['legit_amount_alerted'])} USD.")
amt_order = ["< 10", "10–50", "50–100", "100–250", "250–500", "500–1.000", "≥ 1.000"]
_ba = E["by_amount"]
P(f"{{fig:errors}} cho thấy tỷ lệ phát hiện theo khoảng số tiền và theo nhóm hàng. Giao dịch gian lận bị bỏ sót có số tiền trung vị "
  f"{vn(pm['so_tien_trung_vi'], 2)} USD, so với {vn(pc['so_tien_trung_vi'], 2)} USD ở giao dịch bắt được; "
  f"{vn(pm['ty_le_ban_dem_pct'], 1)}% xảy ra ban đêm, so với {vn(pc['ty_le_ban_dem_pct'], 1)}%; số tiền so với trung bình 30 ngày của thẻ có "
  f"trung vị {vn(pm['so_tien_chia_trung_binh_30_ngay_trung_vi'], 2)} lần, so với {vn(pc['so_tien_chia_trung_binh_30_ngay_trung_vi'], 2)} lần. "
  "Nói cách khác, mô hình bỏ sót chủ yếu các giao dịch gian lận có số tiền nhỏ và không khác thói quen chi tiêu của thẻ, với tỷ lệ xảy ra "
  f"ban ngày cao hơn hẳn ({vn(100 - pm['ty_le_ban_dem_pct'], 0)}% so với {vn(100 - pc['ty_le_ban_dem_pct'], 0)}%), tức những giao dịch trông "
  f"giống giao dịch hợp lệ nhất. Theo khoảng số tiền, tỷ lệ phát hiện thấp nhất ở khoảng 100–250 USD ({vn(100 * _ba['100–250']['recall'], 1)}%) "
  f"và cao nhất từ 250 USD trở lên (từ {vn(100 * min(_ba[k]['recall'] for k in ('250–500', '500–1.000', '≥ 1.000')), 1)}% trở lên); theo nhóm hàng, "
  f"thấp nhất ở du lịch ({vn(100 * E['by_category']['travel']['recall'], 1)}%) và ăn uống ({vn(100 * E['by_category']['food_dining']['recall'], 1)}%), "
  "hai nhóm có ít giao dịch gian lận. Cảnh báo sai thì ngược lại: chúng có số tiền trung vị "
  f"{vn(pf['so_tien_trung_vi'], 2)} USD, gấp {vn(pf['so_tien_chia_trung_binh_30_ngay_trung_vi'], 1)} lần mức trung bình 30 ngày của thẻ, và "
  f"{vn(pf['ty_le_ban_dem_pct'], 1)}% xảy ra ban đêm, tức là những giao dịch hợp lệ mang dáng dấp của gian lận.")
R.figure(str(FIG / "err_01_recall.png"), "errors", "Tỷ lệ gian lận được phát hiện trên tập kiểm tra theo khoảng số tiền và theo nhóm hàng", 15.5)
_bm = E["by_month"]
_pr = [v["pr_auc"] for v in _bm.values()]
_rc = [v["recall"] for v in _bm.values()]
_pc = [v["precision"] for v in _bm.values()]
_dec = _bm["12/2020"]
_others = sorted(v["giao_dich"] for k, v in _bm.items() if k not in ("06/2020", "12/2020"))
P(f"Theo thời gian ({{fig:monthly}}), PR-AUC từng tháng của tập kiểm tra nằm trong khoảng {vn(min(_pr), 3)}–{vn(max(_pr), 3)}, Recall "
  f"{vn(100 * min(_rc), 1)}–{vn(100 * max(_rc), 1)}% và Precision {vn(100 * min(_pc), 1)}–{vn(100 * max(_pc), 1)}%. Mô hình huấn luyện đến "
  "tháng 3/2020 vẫn giữ chất lượng từ cuối tháng 6 đến hết tháng 12, nhưng chất lượng dao động theo tháng. Recall thấp nhất vào tháng "
  f"12/2020 ({vn(100 * _dec['recall'], 1)}%), tháng có {vn(_dec['giao_dich'])} giao dịch, nhiều gấp "
  f"{vn(_dec['giao_dich'] / _others[-1], 1)}–{vn(_dec['giao_dich'] / _others[0], 1)} lần các tháng 7–11 (mùa mua sắm cuối năm) nhưng lại "
  "ít giao dịch gian lận hơn, cho thấy hành vi thay đổi theo mùa ảnh hưởng tới mô hình.")
R.figure(str(FIG / "err_02_monthly.png"), "monthly", "Số giao dịch gian lận, Precision và Recall theo tháng trên tập kiểm tra (tháng 6/2020 chỉ gồm 10 ngày cuối tháng)", 13.5)

HD(2, "1.5.8 Kết quả của luồng thời gian thực")
P(f"Toàn bộ {vn(VER['stream_rows'])} giao dịch của tập kiểm tra được phát qua luồng ở tốc độ 3.000 giao dịch mỗi giây, rồi đối chiếu với "
  "kết quả ngoại tuyến theo mã giao dịch ({tab:verify}).")
R.table("verify", "Đối chiếu kết quả của luồng với kết quả ngoại tuyến", ["Nội dung kiểm tra", "Kết quả"], [
    ["Số giao dịch ra so với vào", f"{vn(VER['stream_rows'])} / {vn(SPL['test']['rows'])}; {VER['duplicates']} trùng; {VER['missing_vs_expected_prefix']} thiếu"],
    ["15 đặc trưng hành vi", f"Khớp trên mọi giao dịch, trừ {VER['features']['log_secs_since_prev']['mismatch']} dòng thuộc trường hợp hai giao dịch của một thẻ trong cùng một giây"],
    ["Điểm của mô hình", f"Sai khác lớn nhất {vn(VER['score']['max_abs_diff'] * 1e5, 1)} × 10⁻⁵"],
    ["Quyết định cảnh báo", f"{VER['alert_disagreements']} khác biệt"],
    ["Cảnh báo", f"{vn(VER['alerts']['alerts'])} cảnh báo: {vn(VER['alerts']['tp'])} đúng, {vn(VER['alerts']['fp'])} sai; bỏ sót {vn(VER['alerts']['fn'])}"],
    ["Precision, Recall, F1", f"{vn(VER['alerts']['precision'], 3)}; {vn(VER['alerts']['recall'], 3)}; {vn(VER['alerts']['f1'], 3)} (trùng với {{tab:models}})"],
    ["Bản tin trong topic `alerts`", vn(VER["alerts_topic_messages"])],
], [5.2, 10.8], size=11)
P(f"Luồng cho ra đúng các cảnh báo của mô hình ngoại tuyến. Có {VER['same_second_ties']} giao dịch thuộc trường hợp một thẻ có hai giao "
  f"dịch trong cùng một giây; thứ tự giữa hai giao dịch đó không xác định, nên ở {VER['features']['log_secs_since_prev']['mismatch']} dòng "
  "đặc trưng “thời gian từ giao dịch liền trước” hoán đổi giá trị giữa hai giao dịch. Không quyết định cảnh báo nào bị ảnh hưởng. Lần chạy "
  f"này có độ trễ trung vị {vn(VER['latency_ms']['p50'])} mili giây và p95 {vn(VER['latency_ms']['p95'])} mili giây. "
  "{fig:dashboard} là bảng theo dõi khi luồng đang chạy.")
R.figure(str(FIG / "dashboard_01_tong_quan.jpg"), "dashboard", "Bảng theo dõi khi luồng đang xử lý khoảng 3.000 giao dịch mỗi giây", 15.5)
FK = FAULT["ket_qua"]
_ev = {e["event"].split(" (")[0]: e for e in FAULT["timeline"]}
_kill = next(e for e in FAULT["timeline"] if e["event"].startswith("SIGKILL"))
_t_prod = next(e for e in FAULT["timeline"] if e["event"].startswith("producer bat dau"))["t"]
_t_back = next(e for e in FAULT["timeline"] if e["event"].startswith("job 2 san sang"))["t"]
P(f"**Thí nghiệm chịu lỗi.** Yêu cầu chịu lỗi ở mục 1.2.1 được kiểm chứng như sau: producer gửi {vn(FAULT['giao_dich_gui'])} giao dịch ở "
  f"tốc độ {vn(FAULT['toc_do_gui'])} giao dịch mỗi giây; khoảng {vn(_kill['t'] - _t_prod)} giây sau khi bắt đầu gửi, toàn bộ tiến trình của "
  f"job bị giết bằng tín hiệu SIGKILL để mô phỏng máy hỏng, khi đó job đã chấm điểm {vn(_kill['da_cham_diem_truoc_khi_giet'])} giao dịch. Job "
  f"ngừng khoảng {vn(_t_back - _kill['t'])} giây (kể cả thời gian khởi động lại), trong lúc producer vẫn gửi và bản tin dồn lại trong "
  "Kafka, rồi chạy tiếp từ checkpoint. {tab:fault} ghi kết quả đối chiếu sau khi xử lý xong.")
_dup_txt = (f"{vn(FK['ban_ghi_trung'])} bản ghi trùng, {'đều giống hệt bản gốc' if FK['ban_trung_giong_het'] else 'có khác biệt'}"
            if FK["ban_ghi_trung"] else "không có bản ghi trùng")
R.table("fault", "Kết quả thí nghiệm chịu lỗi: giết job giữa chừng rồi chạy lại từ checkpoint", ["Nội dung kiểm tra", "Kết quả"], [
    ["Bản ghi kết quả (Parquet)", f"{vn(FK['ban_ghi_parquet'])}; {_dup_txt}"],
    ["Giao dịch bị mất", f"{FK['giao_dich_bi_mat']} trên {vn(FAULT['giao_dich_gui'])}"],
    ["Đặc trưng hành vi lệch so với ngoại tuyến", f"{FK['dac_trung_lech_ngoai_cung_giay']} (không kể các cặp giao dịch cùng một giây)"],
    ["Quyết định cảnh báo khác ngoại tuyến", str(FK["canh_bao_khac_offline"])],
    ["Bản tin trong topic `alerts`", f"{vn(FK['ban_tin_topic_alerts'])} bản tin cho {vn(FK['canh_bao_khac_nhau_trong_topic'])} cảnh báo khác nhau "
                                     f"(đúng bằng {vn(FK['canh_bao'])} cảnh báo cần có)"],
], [6.0, 10.0], size=11)
_dup_note = ("Lần thử này không xuất hiện bản ghi trùng, vì batch đang dở lúc bị giết chưa kịp ghi kết quả. Về nguyên tắc vẫn có thể có "
             "bản trùng nếu job bị giết đúng lúc đã ghi kết quả nhưng chưa ghi checkpoint" if not FK["ban_ghi_trung"] else
             f"Có {vn(FK['ban_ghi_trung'])} bản ghi trùng do batch đang dở được xử lý lại, và các bản trùng giống hệt bản gốc")
P("Kết quả cho thấy trạng thái của các thẻ được khôi phục đúng sau sự cố: không giao dịch nào bị mất và mọi đặc trưng, điểm, cảnh báo đều "
  f"khớp với kết quả ngoại tuyến. Các giao dịch đến trong lúc job ngừng phải chờ lâu nhất {vn(FV['latency_ms']['max'] / 1000, 1)} giây, rồi "
  f"được xử lý ngay khi job chạy lại. {_dup_note}; đó là đặc điểm của cách bảo đảm ít nhất một lần (at-least-once). Hệ thống nhận cảnh báo "
  "vì thế nên loại trùng theo mã giao dịch, hoặc phần ghi kết quả cần được viết lại để ghi đúng một lần.")

HD(2, "1.5.9 Hiệu năng và khả năng mở rộng")
P("{tab:lat_tab} và {fig:lat_fig} so sánh độ trễ của bản đầu tiên và bản sau tối ưu ở bốn tốc độ gửi.")
lat_rows = []
for rate in (500, 1000, 2000, 4000):
    k = f"rate{rate}"
    lat_rows.append([vn(rate), b("baseline", k, "latency_p50_ms"), b("optimized", k, "latency_p50_ms"), b("baseline", k, "latency_p95_ms"),
                     b("optimized", k, "latency_p95_ms"), b("baseline", k, "batch_ms_mean"), b("optimized", k, "batch_ms_mean")])
R.table("lat_tab", "Độ trễ và thời gian xử lý mỗi micro-batch, trước và sau tối ưu (mili giây)",
        ["Tốc độ gửi (giao dịch/giây)", "Trung vị, trước", "Trung vị, sau", "p95, trước", "p95, sau", "Mỗi batch, trước", "Mỗi batch, sau"],
        lat_rows, [3.4, 2.1, 2.1, 2.1, 2.1, 2.1, 2.1], ["c"] * 7, size=11)
R.figure(str(FIG / "bench_01_latency.png"), "lat_fig", "Độ trễ từ lúc gửi đến lúc chấm điểm xong, trước và sau tối ưu", 15.5)
P(f"Sau tối ưu, độ trễ trung vị là {b('optimized', 'rate500', 'latency_p50_ms')} đến {b('optimized', 'rate4000', 'latency_p50_ms')} mili "
  f"giây và p95 là {b('optimized', 'rate500', 'latency_p95_ms')} đến {b('optimized', 'rate4000', 'latency_p95_ms')} mili giây, giảm khoảng "
  "bốn lần so với bản đầu và đạt mục tiêu trung vị dưới 1 giây. Độ trễ cảnh báo nằm trong cùng khoảng (bảng đầy đủ ở Phụ lục C). Khi gửi "
  f"nhanh nhất có thể, bản tối ưu nhận {b('optimized', 'max', 'input_rate')} giao dịch mỗi giây với độ trễ trung vị "
  f"{b('optimized', 'max', 'latency_p50_ms')} mili giây và không tồn đọng. Khi xử lý dữ liệu đã nạp sẵn trong Kafka, năng lực tối đa là "
  f"{vn(CAPACITY['optimized'])} giao dịch mỗi giây, so với {vn(CAPACITY['baseline'])} của bản đầu.")
P("Ở bản đầu, mỗi micro-batch mất khoảng 2,6 đến 3,1 giây dù có ít hay nhiều giao dịch, tức chi phí cố định chiếm gần hết thời gian. "
  "{tab:optim} liệt kê các thay đổi theo thứ tự thực hiện, mỗi dòng là một lần đo 20 giây ở 2.000 giao dịch mỗi giây.")
R.table("optim", "Các bước tối ưu và tác dụng đo được ở 2.000 giao dịch mỗi giây", ["Thay đổi", "Mỗi batch (ms)", "Độ trễ trung vị (ms)"], [
    ["Bản đầu: chấm điểm riêng cho từng thẻ, chu kỳ 1 giây", "khoảng 2.830", "2.980"],
    ["Chấm điểm theo lô; bước có trạng thái chỉ nhận 8 cột và trả 2 cột; lịch sử lưu dạng nhị phân; các batch chạy nối tiếp", "khoảng 1.450", "1.866"],
    ["Gom thẻ vào 64 ngăn trạng thái", "khoảng 830", "1.091"],
    ["Nạp bộ kết nối Kafka bằng `spark.jars` thay cho `spark.jars.packages`", "khoảng 645", "825"],
    ["Bỏ tệp JAR của Spark khỏi đường dẫn nạp mô-đun của tiến trình Python", "khoảng 600", "760"],
], [10.2, 2.7, 3.1], ["l", "c", "c"], size=11)
P("Hai thay đổi đầu giảm số lần gọi và lượng dữ liệu trao đổi giữa Spark và các tiến trình Python. Hai thay đổi cuối xử lý một nguyên nhân "
  "khó thấy, tìm ra bằng cách đo thời gian từng bước bên trong tiến trình Python của Spark. Ở đầu mỗi tác vụ, PySpark làm mới bộ đệm nạp "
  "mô-đun của Python, và từ Python 3.10 thao tác này đọc lại mục lục của mọi tệp nén nằm trên đường dẫn nạp mô-đun. Khi bộ kết nối Kafka "
  "được khai báo bằng `spark.jars.packages`, Spark đặt cả 11 tệp JAR của nó, tổng cộng 58 MB với gần 32.000 mục, lên đường dẫn đó. Mỗi lần "
  "làm mới vì thế mất khoảng 100 mili giây, và việc này lặp lại ở mọi micro-batch. Khai báo các tệp JAR bằng `spark.jars` giữ chúng trên "
  "đường dẫn của Java mà không đưa vào đường dẫn của Python.")
P("Một số hướng đã thử nhưng không có tác dụng: tăng số partition trạng thái từ 4 lên 8 làm mỗi batch chậm hơn (759 so với 600 mili giây); "
  "đổi sang kho trạng thái RocksDB không nhanh hơn; chạy thử với trạng thái rỗng cho cùng thời gian, nên kích thước trạng thái không phải "
  "điểm nghẽn.")
_sz = {int(r["cau_hinh"][1:]): r for r in SCALE if r["thi_nghiem"].startswith("tao dac trung theo lo, 12")}
_cb = {}  # so ban du lieu -> {so luong CPU: dong}
for _r in SCALE:
    if _r["thi_nghiem"].startswith("tao dac trung theo lo, du lieu x"):
        _cb.setdefault(int(_r["thi_nghiem"].rsplit("x", 1)[1]), {})[int(_r["cau_hinh"].split()[0])] = _r
_s = {int(r["cau_hinh"].split()[0]): r for r in SCALE if r["thi_nghiem"].startswith("luong")}
_K = sorted(_sz)
_kmax, _kc = _K[-1], max(_cb)  # du lieu lon nhat; du lieu nhan ban lon nhat co thi nghiem so luong
_bsp = {k: float(d[2]["giay"]) / float(d[12]["giay"]) for k, d in _cb.items()}  # nhanh gap bao nhieu lan tu 2 len 12 luong
_ssp = {c: float(_s[c]["dong_moi_giay"]) / float(_s[2]["dong_moi_giay"]) for c in _s}
_t = lambda k: float(_sz[k]["giay"])
P("**Khả năng mở rộng.** Ba thí nghiệm đo cách hệ thống tận dụng thêm dữ liệu và thêm CPU. Máy thí nghiệm có 6 nhân vật lý, mỗi nhân chạy "
  "hai luồng (siêu phân luồng), tổng cộng 12 luồng; số luồng Spark được dùng là tham số N của chế độ cục bộ local[N]. Thứ nhất, dữ liệu "
  f"được nhân bản {', '.join(str(k) for k in _K[:-1])} và {_kmax} lần, mỗi bản là một tập thẻ mới, rồi chạy toàn bộ phép tạo đặc trưng "
  "bằng Spark với 12 luồng; số partition của bước trộn dữ liệu (shuffle) tăng theo kích thước dữ liệu, 48 partition cho mỗi bản, để mỗi "
  f"tác vụ xử lý lượng dữ liệu như nhau. Thứ hai, cùng phép tạo đặc trưng chạy với 2, 4, 8 và 12 luồng, trên dữ liệu gốc và trên dữ liệu "
  f"nhân bản {_kc} lần. Thứ ba, năng lực xử lý tối đa của luồng streaming được đo với cùng các số luồng đó. Kết quả ở {{tab:scaling}}, "
  "{tab:scaling_stream} và {fig:scaling_fig}.")
_lab = {"tao dac trung theo lo, 12 nhan": "Theo dữ liệu, 12 luồng"}
_lab.update({f"tao dac trung theo lo, du lieu x{k}": f"Theo số luồng, dữ liệu {'gốc' if k == 1 else f'×{k}'}" for k in _cb})
R.table("scaling", "Thời gian tạo đặc trưng theo kích thước dữ liệu và theo số luồng CPU (trung vị các lần đo)",
        ["Thí nghiệm", "Cấu hình", "Số giao dịch", "Thời gian (giây)", "Giao dịch/giây", "Ghi tạm xuống đĩa (MB)"],
        [[_lab[r["thi_nghiem"]], r["cau_hinh"].replace("x", "×").replace("nhan", "luồng"), vn(r["so_dong"]),
          vn(r["giay"], 1), vn(r["dong_moi_giay"]), vn(r["tran_dia_mb"])] for r in SCALE if not r["thi_nghiem"].startswith("luong")],
        [5.0, 1.9, 2.6, 2.1, 2.2, 2.2], ["l", "c", "r", "r", "r", "r"], size=10)
R.table("scaling_stream", "Năng lực xử lý tối đa của luồng streaming theo số luồng CPU",
        ["Số luồng CPU", "Giao dịch/giây", "So với 2 luồng", "Thời gian mỗi micro-batch (ms)"],
        [[str(c), vn(_s[c]["dong_moi_giay"]), f"{vn(_ssp[c], 2)} lần", vn(_s[c]["batch_ms"])] for c in sorted(_s)],
        [3.0, 3.4, 3.2, 4.6], ["c", "r", "r", "r"], size=11)
R.figure(str(FIG / "bench_03_scaling.png"), "scaling_fig", "Thời gian tạo đặc trưng theo kích thước dữ liệu (trái) và hệ số tăng tốc theo số luồng CPU (phải)", 15.5)
def _num(x):  # o trong trong CSV (chi so chua do) -> None
    return float(x) if str(x).strip() not in ("", "nan") else None


_big_k = [k for k in _K if k >= 5]
_rate_big = [float(_sz[k]["dong_moi_giay"]) for k in _big_k]
_spill0 = [k for k in _K if not _num(_sz[k]["tran_dia_mb"])]
_io_x1 = [v for v in (_num(r["cho_dia_pct"]) for r in _cb[1].values()) if v is not None]
P(f"Theo kích thước dữ liệu, thời gian tạo đặc trưng tăng từ {vn(_t(1), 1)} giây với {vn(_sz[1]['so_dong'])} giao dịch lên {vn(_t(_kmax), 1)} "
  f"giây với {vn(_sz[_kmax]['so_dong'])} giao dịch: dữ liệu gấp {_kmax} lần thì thời gian gấp {vn(_t(_kmax) / _t(1), 1)} lần, nhanh hơn nhiều so "
  f"với mức tăng tỉ lệ thuận (đường nét đứt ở {{fig:scaling_fig}}). Tốc độ xử lý giảm từ {vn(_sz[1]['dong_moi_giay'])} giao dịch mỗi giây ở ×1 "
  f"xuống còn {vn(min(_rate_big) / 1000)}–{vn(max(_rate_big) / 1000)} nghìn ở ×{' và ×'.join(str(k) for k in _big_k)}. Nguyên nhân là bộ nhớ: dữ "
  f"liệu trung gian của bước trộn tăng theo dữ liệu, tới {vn(float(_sz[_kmax]['tron_mb']) / 1024, 1)} GB ở ×{_kmax}, trong khi 12 tác vụ chạy "
  "đồng thời chỉ có chung phần bộ nhớ thực thi của driver 4 GB. Từ ×5 trở lên, Spark phải ghi tạm dữ liệu xuống đĩa rồi đọc lại ("
  + ", ".join(f"{vn(_sz[k]['tran_dia_mb'])} MB ở ×{k}" for k in _big_k)
  + f"; không có ở ×{' và ×'.join(str(k) for k in _spill0)}), và ổ đĩa trở thành điểm nghẽn: trong lần chạy ×{_kmax}, có ít nhất một tiến "
  f"trình phải chờ đọc ghi đĩa trong {vn(_num(_sz[_kmax]['cho_dia_pct']), 0)}% thời gian, so với không quá {vn(max(_io_x1), 1)}% ở các lần "
  "chạy dữ liệu gốc. Đây đúng là giới hạn của một máy đơn mà cụm nhiều máy, với tổng bộ nhớ và số ổ đĩa lớn hơn, khắc phục được.")
P("Cách chia partition trên là kết quả của hai lần thử không thành công. Lần đầu, số partition giữ cố định 48 và Spark để chế độ thực thi "
  "thích ứng (Adaptive Query Execution, AQE) tự gộp các partition nhỏ như mặc định: lần chạy ×10 dừng giữa chừng vì Spark hết bộ nhớ thực "
  "thi (lỗi SparkOutOfMemoryError ở bước tính cửa sổ), do mỗi tác vụ phải sắp xếp và giữ khoảng 386 nghìn dòng trong khi 12 tác vụ chạy "
  "đồng thời dùng chung bộ nhớ 4 GB của driver. Lần thứ hai tăng số partition theo dữ liệu nhưng vẫn để AQE tự gộp; theo mặc định AQE gộp "
  "các partition nhỏ thành khối tới 64 MB, và cả lần chạy ×2 lẫn ×5 đều hết bộ nhớ. Chỉ khi tắt việc tự gộp "
  "(spark.sql.adaptive.coalescePartitions.enabled = false), lượng dữ liệu mỗi tác vụ mới giữ như ở ×1 và các lần chạy hoàn thành. Trên "
  "cụm thật cũng vậy: số partition và lượng dữ liệu mỗi tác vụ phải được chọn theo dữ liệu và bộ nhớ, không thể để mặc định.")
_g = lambda k, c: float(_cb[k][c]["giay"])
_best = min(_cb[_kc], key=lambda c: _g(_kc, c))
P(f"Theo số luồng, phép tạo đặc trưng trên dữ liệu gốc nhanh lên ít: từ 2 lên 8 luồng, thời gian giảm từ {vn(_g(1, 2), 1)} xuống "
  f"{vn(_g(1, 8), 1)} giây ({vn(_g(1, 2) / _g(1, 8), 1)} lần), "
  + (f"còn 12 luồng ({vn(_g(1, 12), 1)} giây) không nhanh hơn 8 luồng. " if _g(1, 12) >= _g(1, 8) else f"và 12 luồng mất {vn(_g(1, 12), 1)} giây. ")
  + "Với 1,85 triệu giao dịch, một phần đáng kể thời gian là các bước không chia song song được hoặc không phụ thuộc số luồng (khởi động, "
  "lập kế hoạch, đọc và trộn dữ liệu), và máy chỉ có 6 nhân vật lý. "
  + (f"Trên dữ liệu ×{_kc}, thêm luồng còn làm chậm đi: nhanh nhất là {_best} luồng ({vn(_g(_kc, _best), 1)} giây), còn 12 luồng mất "
     f"{vn(_g(_kc, 12), 1)} giây{', chậm hơn cả 2 luồng (' + vn(_g(_kc, 2), 1) + ' giây)' if _g(_kc, 12) > _g(_kc, 2) else ''}. "
     if _best < 12 else f"Trên dữ liệu ×{_kc}, 12 luồng nhanh nhất ({vn(_g(_kc, 12), 1)} giây). ")
  + "Mỗi luồng thêm vào là thêm một tác vụ chạy đồng thời, nên phần bộ nhớ của mỗi tác vụ nhỏ đi: lượng dữ liệu ghi tạm xuống đĩa tăng từ "
  f"{vn(_cb[_kc][2]['tran_dia_mb'])} MB với 2 luồng lên {vn(_cb[_kc][4]['tran_dia_mb'])}, {vn(_cb[_kc][8]['tran_dia_mb'])} và "
  f"{vn(_cb[_kc][12]['tran_dia_mb'])} MB với 4, 8 và 12 luồng, và tỉ lệ thời gian phải chờ đĩa tăng từ {vn(_num(_cb[_kc][2]['cho_dia_pct']), 1)}% "
  f"lên {vn(_num(_cb[_kc][12]['cho_dia_pct']), 1)}%. Khi bộ nhớ và ổ đĩa là điểm nghẽn, thêm CPU không giúp được mà cần thêm bộ nhớ hoặc thêm "
  "máy.")
P("Năng lực của luồng streaming tăng từ "
  f"{vn(_s[2]['dong_moi_giay'])} giao dịch mỗi giây với 2 luồng lên {vn(_s[4]['dong_moi_giay'])} với 4 luồng và {vn(_s[8]['dong_moi_giay'])} "
  f"với 8 luồng, rồi không tăng nữa ({vn(_s[12]['dong_moi_giay'])} với 12 luồng). Lý do là mỗi micro-batch chỉ có 6 tác vụ đọc Kafka (topic "
  "có 6 partition) và 4 tác vụ ở bước có trạng thái và chấm điểm, nên quá 6 luồng thì không còn việc để chia thêm. Muốn dùng hết CPU phải "
  "tăng số partition của topic và của trạng thái, nhưng như đã nêu ở trên, thêm partition trạng thái làm mỗi micro-batch chậm hơn ở tải "
  f"hiện tại. Lần đo với 12 luồng ở đây cho {vn(_s[12]['dong_moi_giay'])} giao dịch mỗi giây, cao hơn con số {vn(CAPACITY['optimized'])} đo "
  "trước đó cho cùng cấu hình, cho thấy mức dao động giữa các lần đo.")
_rep = max((r for r in SCALE if not r["thi_nghiem"].startswith("luong")), key=lambda r: int(float(r["so_lan_do"])))
P("Mọi mức tăng đều thấp hơn nhiều so với tỉ lệ 6 lần của số luồng, vì bốn lý do: máy chỉ có 6 nhân vật lý, nên từ 6 lên 12 luồng các luồng "
  "mới phải dùng chung nhân với luồng có sẵn; bộ nhớ của Spark có hạn nên dữ liệu lớn phải ghi tạm xuống đĩa; một phần công việc vẫn chạy "
  "tuần tự; và Kafka, hệ điều hành cùng các ứng dụng khác dùng chung CPU, bộ nhớ và ổ đĩa với Spark. Máy thí nghiệm là máy tính cá nhân "
  "nên thời gian đo dao động đáng kể: ví dụ dữ liệu "
  f"{'gốc' if _rep['cau_hinh'] in ('x1', '12 nhan') else _rep['cau_hinh'].replace('x', '×')} với 12 luồng được đo "
  f"{int(float(_rep['so_lan_do']))} lần, cho {vn(_rep['giay_min'], 1)} đến {vn(_rep['giay_max'], 1)} giây; {{tab:scaling}} ghi trung vị của "
  "các lần đo. Đây là thí nghiệm trên một máy; khả năng mở rộng theo chiều ngang trên cụm nhiều máy cần được đánh giá riêng.")
HD(2, "1.5.10 Giải thích kết quả")
P("**Vì sao mô hình cây tăng cường tốt nhất.** Quan hệ giữa đặc trưng và gian lận trong dữ liệu này không tuyến tính: gian lận tập trung ở "
  "vài khoảng tiền và vài khung giờ ({fig:hour}, {fig:amount}), và phụ thuộc vào sự kết hợp giữa số tiền, giờ, nhóm hàng và hành vi của "
  "thẻ. Cây quyết định chia được không gian đặc trưng thành các vùng như vậy, còn Logistic Regression chỉ học được một ranh giới tuyến "
  f"tính nên PR-AUC chỉ đạt {m('Logistic Regression (Spark)', 'full', 'pr_auc')}.")
P("**Vì sao Isolation Forest kém.** Mô hình này không dùng nhãn và coi điểm hiếm là điểm bất thường. Nhưng nhiều giao dịch hợp lệ cũng "
  "hiếm, ví dụ giao dịch có số tiền rất lớn, trong khi nhiều giao dịch gian lận lại có số tiền và giờ giấc không quá khác thường. Khi có "
  "nhãn, mô hình có giám sát tận dụng được thông tin mà phát hiện bất thường bỏ qua.")
P("**Vì sao đặc trưng hành vi có tác dụng.** Trung bình trên toàn bộ dữ liệu, một giao dịch gian lận có số tiền gấp 5,62 lần mức trung bình "
  "30 ngày của thẻ, so với 1,03 lần ở giao dịch hợp lệ; số tiền bằng 0,90 lần giá trị lớn nhất trong 30 ngày, so với 0,16 lần; và trong 1 "
  "giờ trước đó thẻ có 0,68 giao dịch, so với 0,20. Nói cách khác, cùng một số tiền có thể bình thường với thẻ này nhưng bất thường với thẻ "
  "khác, và kẻ gian thường thực hiện nhiều giao dịch liên tiếp. Đặc trưng cơ bản không biểu diễn được hai điều đó.")
P("**Vì sao XGBoost và LightGBM hơn các mô hình cây của Spark MLlib.** Một phần do thuật toán, nhưng phần đáng kể do điều kiện thí nghiệm: "
  "Random Forest và GBT của Spark dùng tham số cố định với 60 cây và 80 vòng, còn XGBoost và LightGBM được tối đa 2.000 cây với dừng sớm. "
  "So sánh giữa hai nhóm vì thế chưa hoàn toàn công bằng, và không nên kết luận rằng Spark MLlib kém hơn về bản chất.")
_drop = sorted(((k, r["val_pr_auc"], r["pr_auc"]) for k, r in RUNS.items() if k[1] == "full"), key=lambda x: -x[2])
_all_drop = all(r["pr_auc"] < r["val_pr_auc"] for r in RUNS.values())
P(f"**Vì sao kết quả trên tập kiểm tra thấp hơn trên validation.** {'Mọi' if _all_drop else 'Hầu hết'} mô hình có PR-AUC trên tập kiểm "
  f"tra thấp hơn trên validation, ví dụ XGBoost từ {vn(RUNS[('XGBoost', 'full')]['val_pr_auc'], 3)} xuống {vn(RUNS[('XGBoost', 'full')]['pr_auc'], 3)} "
  f"và GBT từ {vn(RUNS[('GBT (Spark)', 'full')]['val_pr_auc'], 3)} xuống {vn(RUNS[('GBT (Spark)', 'full')]['pr_auc'], 3)}. Tập kiểm tra xa thời "
  f"điểm huấn luyện hơn và có tỷ lệ gian lận thấp hơn ({vn(SPL['test']['fraud_rate_pct'], 3)}% so với 0,556% ở validation); với cùng khả "
  "năng phân biệt, tỷ lệ gian lận thấp hơn làm Precision và PR-AUC thấp hơn. Đây là dấu hiệu phân bố dữ liệu thay đổi theo thời gian "
  "[@lucas]: hệ thống thật cần theo dõi chất lượng theo thời gian và huấn luyện lại định kỳ.")
P("**Vì sao độ trễ của bản đầu cao và gần như không phụ thuộc tải.** Mô hình và phép tính đặc trưng chỉ chiếm một phần nhỏ thời gian. Phần "
  "lớn là chi phí cố định của mỗi micro-batch: gọi hàm Python theo từng khóa, trao đổi dữ liệu giữa Spark và Python, và khởi tạo tác vụ. "
  "Vì chi phí này không phụ thuộc số giao dịch, giảm tải không làm độ trễ giảm; chỉ giảm chính chi phí cố định mới có tác dụng.")

# ---------------------------------------------------------------- 1.6
HD(1, "1.6 Kết luận")
HD(2, "1.6.1 Kết quả đạt được")
BL([
    "Xây dựng được hệ thống phát hiện gian lận thời gian thực hoàn chỉnh trên Kafka và Spark Structured Streaming, từ nguồn giao dịch đến "
    "cảnh báo và bảng theo dõi, chạy được bằng một lệnh Docker Compose.",
    f"Mô hình XGBoost với 37 đặc trưng đạt PR-AUC {m('XGBoost', 'full', 'pr_auc')} và F1 {m('XGBoost', 'full', 'f1')} trên tập kiểm tra "
    f"tách theo thời gian: phát hiện {vn(XF['tp'])} trong {vn(SPL['test']['fraud'])} giao dịch gian lận với {vn(XF['fp'])} cảnh báo sai.",
    f"Định lượng được đóng góp của đặc trưng hành vi theo thẻ: PR-AUC của các mô hình cây tăng từ {vn(min(gain(k) for k in ORDER[2:]), 2)} "
    f"đến {vn(max(gain(k) for k in ORDER[2:]), 2)}; qua {n_seeds} lần chạy, mức tăng này lớn hơn nhiều lần độ dao động giữa các lần chạy.",
    f"Phân tích lỗi cho thấy mô hình chặn được {vn(ERR['fraud_amount_caught_pct'], 1)}% giá trị tiền gian lận; các vụ bị bỏ sót chủ yếu là "
    "giao dịch nhỏ, không khác thói quen của thẻ.",
    f"Chỉ ra rằng cách chia dữ liệu quyết định độ lớn của kết quả: cùng mô hình, chia ngẫu nhiên cho PR-AUC {vn(PROTO[1]['pr_auc'], 3)} và "
    f"dùng SMOTE trước khi chia cho {vn(PROTO[2]['pr_auc'], 3)}, so với {vn(PROTO[0]['pr_auc'], 3)} khi chia theo thời gian.",
    "Kiểm chứng được rằng luồng thời gian thực cho đúng kết quả của mô hình ngoại tuyến trên toàn bộ tập kiểm tra, không trùng và không "
    "mất giao dịch, kể cả khi job bị giết đột ngột giữa chừng rồi chạy lại từ checkpoint.",
    f"Giảm độ trễ trung vị từ khoảng 3 giây xuống {b('optimized', 'rate500', 'latency_p50_ms')}–{b('optimized', 'rate4000', 'latency_p50_ms')} "
    f"mili giây và xác định được nguyên nhân gốc của chi phí cố định mỗi micro-batch; năng lực tối đa đạt {vn(CAPACITY['optimized'])} giao "
    "dịch mỗi giây trên một máy đơn.",
    f"Đo được khả năng mở rộng trên một máy: phép tạo đặc trưng xử lý {vn(_sz[_kmax]['so_dong'])} giao dịch (gấp {_kmax} lần dữ liệu gốc) "
    f"trong {vn(_t(_kmax), 1)} giây sau khi chỉnh cách chia partition để không hết bộ nhớ, và chỉ ra rằng trên một máy, bộ nhớ và ổ đĩa "
    f"nghẽn trước CPU: dữ liệu càng lớn càng phải ghi tạm xuống đĩa, và với dữ liệu ×{_kc} thì dùng quá {_best} luồng CPU còn làm chậm đi; "
    "năng lực của luồng streaming ngừng tăng sau 8 luồng vì bị giới hạn bởi số partition của Kafka và của trạng thái.",
])
HD(2, "1.6.2 Hạn chế")
BL([
    "Dữ liệu là dữ liệu giả lập với quy luật gian lận tương đối đơn giản, nên các chỉ số chất lượng cao hơn mức có thể đạt trên dữ liệu "
    "thật. Dữ liệu chỉ có 999 thẻ, nên mỗi micro-batch chạm gần như mọi thẻ; hệ thống thật có hàng triệu thẻ và mỗi batch chỉ chạm một "
    "phần nhỏ.",
    "Mọi thành phần chạy trên một máy, nên producer, Kafka và Spark tranh tài nguyên với nhau; thí nghiệm mở rộng mới thay đổi kích thước "
    "dữ liệu và số luồng CPU trên một máy 6 nhân, chưa chạy trên cụm nhiều máy. Mỗi tốc độ gửi chỉ đo một lần; thời gian trong thí nghiệm "
    "mở rộng dao động đáng kể giữa các lần đo vì máy dùng chung với các ứng dụng khác.",
    "Chỉ XGBoost và LightGBM được chạy lại nhiều lần; các mô hình Spark MLlib và Isolation Forest mới chạy một lần, trong khi kết quả của "
    "chúng dao động khi thứ tự dữ liệu thay đổi. Chưa tinh chỉnh siêu tham số; so sánh giữa Spark MLlib và XGBoost, LightGBM chưa công bằng "
    "hoàn toàn.",
    "Độ trễ còn khoảng 0,6 giây mỗi micro-batch là giới hạn của cách xử lý theo micro-batch; khoảng 10 giây đầu sau khi khởi động chậm "
    "hơn hẳn.",
    "Gom thẻ theo ngăn là một đánh đổi: giảm số lần gọi hàm nhưng mỗi batch phải ghi lại toàn bộ trạng thái của ngăn, nên số ngăn phải "
    "tăng theo số thẻ.",
    "Hệ thống giả định nhãn có sẵn để đánh giá và không cập nhật mô hình khi hành vi thay đổi, trong khi phân tích theo tháng cho thấy "
    "chất lượng giảm vào mùa mua sắm cuối năm. Kết quả được ghi theo cách ít nhất một lần, nên về nguyên tắc có thể có bản ghi trùng sau "
    "sự cố.",
    "Số liệu so sánh trước và sau tối ưu ở mục 1.5.9 (độ trễ, năng lực tối đa) được đo trước khi sửa lỗi lệch thời gian trong dữ liệu "
    "(mục 1.4.2) và huấn luyện lại mô hình; việc sửa không đổi cách xử lý của luồng, và các lần đo sau khi sửa (toàn bộ tập kiểm tra ở mục "
    "1.5.8, thí nghiệm mở rộng ở mục 1.5.9) cho kết quả cùng mức.",
])
HD(2, "1.6.3 Hướng phát triển")
BL([
    "Thử nghiệm trên dữ liệu lớn hơn và trên cụm nhiều máy để đánh giá khả năng mở rộng theo chiều ngang.",
    "Dùng bộ máy xử lý từng sự kiện như Apache Flink [@flink] để đưa độ trễ xuống mức dưới 100 mili giây.",
    "Bổ sung cơ chế nhận nhãn đến trễ và huấn luyện lại định kỳ để thích ứng với concept drift, theo hướng của [@dalpozzolo].",
    "Tinh chỉnh siêu tham số, chạy lại nhiều lần cả các mô hình Spark MLlib; thử kết hợp mô hình cây với mô hình chuỗi theo gợi ý "
    "của [@jurgovsky].",
    "Thêm phần giải thích cho từng cảnh báo để hỗ trợ điều tra viên, và bảo đảm ghi kết quả đúng một lần.",
])

# ================================================================ LAM VIEC NHOM
HD(0, "LÀM VIỆC NHÓM", center=True, page_break=True)
P("**1. Cách thức làm việc nhóm**", indent=False)
P("[Nhóm điền: mô tả ngắn gọn cách nhóm trao đổi và phối hợp, ví dụ họp trực tiếp hay trực tuyến, công cụ dùng để chia sẻ mã nguồn và "
  "tài liệu, cách phân công và kiểm tra chéo kết quả.]")
P("**2. Phân chia công việc**", indent=False)
R.table("", "", ["STT", "Công việc", "Người thực hiện", "Mức độ hoàn thành"], [
    ["1", "Tìm hiểu đề tài và các công trình liên quan", "", ""],
    ["2", "Dựng môi trường Docker (Kafka, Spark)", "", ""],
    ["3", "Thu thập và phân tích khám phá dữ liệu", "", ""],
    ["4", "Tạo đặc trưng, huấn luyện và so sánh mô hình", "", ""],
    ["5", "Xây dựng luồng thời gian thực (producer, Spark Structured Streaming)", "", ""],
    ["6", "Bảng theo dõi; đo và tối ưu hiệu năng", "", ""],
    ["7", "Viết báo cáo và bài báo", "", ""],
], [1.2, 8.0, 3.8, 3.0], ["c", "l", "l", "c"], size=12, numbered=False)
P("**3. Tổng số lần gặp nhau:** [số] buổi.", indent=False)
P("**4. Tổng thời gian gặp nhau:** [số] giờ.", indent=False)

# ================================================================ TAI LIEU THAM KHAO
HD(0, "TÀI LIỆU THAM KHẢO", center=True, page_break=True)
R.references()

# ================================================================ PHU LUC
HD(0, "PHỤ LỤC", center=True, page_break=True)
P("**A. Cấu trúc mã nguồn**", indent=False)
R.code([
    "docker-compose.yml        Kafka + ứng dụng Spark + bảng theo dõi",
    "Dockerfile, requirements.txt",
    "src/common.py             hằng số, đường dẫn, hàm đánh giá",
    "src/download_data.py      tải dữ liệu từ Kaggle",
    "src/prepare_data.py       CSV -> Parquet",
    "src/eda.py                phân tích khám phá dữ liệu",
    "src/features.py           tạo đặc trưng, chia dữ liệu theo thời gian",
    "src/train_local.py        XGBoost, LightGBM, Isolation Forest",
    "src/train_spark.py        Logistic Regression, Random Forest, GBT (Spark MLlib)",
    "src/producer.py           giả lập nguồn giao dịch",
    "src/streaming_job.py      luồng Spark Structured Streaming",
    "src/stream_features.py    đặc trưng hành vi từ trạng thái",
    "src/verify_stream.py      đối chiếu luồng với kết quả ngoại tuyến",
    "src/benchmark.py          đo độ trễ và thông lượng",
    "src/fault_test.py         thí nghiệm chịu lỗi",
    "src/train_seeds.py        chạy lại mô hình chính với nhiều seed",
    "src/split_protocol.py     so sánh các cách chia dữ liệu",
    "src/analyze_errors.py     phân tích lỗi trên tập kiểm tra",
    "src/scale_test.py         thí nghiệm khả năng mở rộng",
    "dashboard/app.py          bảng theo dõi (Streamlit)",
])
P("**B. Cách chạy**", indent=False)
R.code([
    "docker compose up -d --build",
    "docker compose exec app python src/download_data.py",
    "docker compose exec app python src/prepare_data.py",
    "docker compose exec app python src/features.py",
    "docker compose exec app python src/train_local.py",
    "docker compose exec app python src/train_spark.py",
    "docker compose exec app python src/reset_stream.py",
    "docker compose exec app python src/streaming_job.py        (cửa sổ 1)",
    "docker compose exec app python src/producer.py --rate 500  (cửa sổ 2)",
    "docker compose exec app python src/verify_stream.py",
    "docker compose exec app python src/fault_test.py",
    "docker compose exec app python src/train_seeds.py",
    "docker compose exec app python src/split_protocol.py",
    "docker compose exec app python src/analyze_errors.py",
    "docker compose exec app python src/scale_test.py plan",
])
P("Bảng theo dõi mở tại địa chỉ http://localhost:8501 sau lệnh đầu tiên.", indent=False)
P("**C. Số liệu hiệu năng đầy đủ**", indent=False)
P("{tab:benchfull} gồm cả độ trễ cảnh báo và trường hợp gửi nhanh nhất có thể. Ở trường hợp cuối, tốc độ gửi thực tế của hai cấu hình "
  "khác nhau vì producer và luồng xử lý tranh CPU trên cùng một máy, nên hai dòng đó không so sánh trực tiếp được với nhau.")
full_rows = []
for label, name in (("rate500", "500"), ("rate1000", "1.000"), ("rate2000", "2.000"), ("rate4000", "4.000"), ("max", "Tối đa")):
    for tag, tname in (("baseline", "Trước"), ("optimized", "Sau")):
        full_rows.append([name, tname, b(tag, label, "input_rate"), b(tag, label, "latency_p50_ms"), b(tag, label, "latency_p95_ms"),
                          b(tag, label, "latency_p99_ms"), b(tag, label, "alert_latency_p50_ms"), b(tag, label, "alert_latency_p95_ms")])
R.table("benchfull", "Số liệu hiệu năng đầy đủ, trước và sau tối ưu (độ trễ tính bằng mili giây)",
        ["Tốc độ đặt", "Bản", "Tốc độ gửi thực tế", "Trễ p50", "Trễ p95", "Trễ p99", "Cảnh báo p50", "Cảnh báo p95"],
        full_rows, [2.0, 1.5, 2.6, 1.8, 1.8, 1.8, 2.3, 2.2], ["c"] * 8, size=10)

# ================================================================ TU DANH GIA
HD(0, "TỰ ĐÁNH GIÁ", center=True, page_break=True)
H.unstyle_headings(rubric)
R.append_elements([rubric])

R.save(str(OUT))
print(f"Da luu {OUT.name}: {R.n['Hình']} hinh, {R.n['Bảng']} bang, {R.n['eq']} cong thuc, {len(R.cited)} tai lieu tham khao")
