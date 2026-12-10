#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精核 · OCR 子进程 worker（在组件 venv 的 Python 下运行）。

为什么需要独立 worker：主程序零第三方依赖（PyInstaller 打包不带 OCR 包），
而 rapidocr-onnxruntime / pymupdf 装在软件自管的 venv 里。故 OCR 走子进程：
主进程把 PDF 路径交给 venv python 执行本脚本，识别结果写进指定的输出文件。

约定：
    python ocr_worker.py <pdf_path> <out_txt_path> [--max-pages N]

依赖（由 ocr 组件点击安装到 venv）：
    pymupdf              —— 把 PDF 页渲染成像素（替代 poppler）
    rapidocr-onnxruntime —— 纯 Python OCR（替代 tesseract，自带中英模型）

成功：退出码 0，识别文本写入 out_txt_path（UTF-8）；
      置信度统计写入旁车 <out_txt_path>.meta.json（不影响原接口）。
失败：退出码非 0，原因写 stderr。

v1.7.2 增强（不触碰冻结内核 extract.py）：
    1. 引入离线 OCR 清洗（水印 / 高置信误识 / 断行折叠），清洗模块随包携带；
    2. 保留 RapidOCR 每页置信度，输出平均置信度与低置信页数供上层提示；
    3. 逐页释放像素缓冲，降低大文件 OCR 的内存峰值。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# 低置信页阈值：低于此平均分的页会被计数，仅用于提示，不阻断产物。
# v2.1.10：外置到 tuning（JINGHE_OCR_LOW_CONF），保留常量名供兼容读取。
def _low_conf_page() -> float:
    try:
        import tuning
        return tuning.ocr_low_conf()
    except Exception:
        import os
        try:
            v = float(os.environ.get("JINGHE_OCR_LOW_CONF", "0.60"))
            return v if 0.0 <= v <= 1.0 else 0.60
        except (TypeError, ValueError):
            return 0.60


_LOW_CONF_PAGE = _low_conf_page()
_SIDECAR_SUFFIX = ".meta.json"
# v2.1.7：页级进度旁车（与质量旁车同目录、同命名法）
_PROGRESS_SUFFIX = ".progress.json"

# v2.1.7：页级并行时**每个子进程各自懒加载**一份 OCR 引擎。
# 引擎实例不可跨进程共享，模型加载有固定开销（每进程一次），
# 所以用模块级缓存——本进程第一次用到时才建，之后复用。
_PROC_ENGINE = None


def _render_matrix():
    """OCR 渲染倍率（v2.1.8 由 2.0 降到 1.5）。

    真机基准（4 页 × 交叉顺序，预热后）：2.0 用 8.69s 识别 1400 字符；
    1.5 用 6.75s 识别 1360 字符——**快 22-25%，字符仅少 2.9%**。
    2x 渲染出的 PNG 比 1.5x 大 65%，纯属白算的像素。
    可用 JINGHE_OCR_SCALE 覆盖（1.0-3.0），高级用户自行权衡清晰度。
    """
    try:
        import tuning
        return tuning.ocr_scale()
    except Exception:
        # worker 由组件 venv 执行，media/ 未必在 sys.path——兜底读环境变量
        import os
        try:
            v = float(os.environ.get("JINGHE_OCR_SCALE", "1.5"))
            if 1.0 <= v <= 3.0:
                return v
        except (TypeError, ValueError):
            pass
        return 1.5


def _new_matrix():
    import fitz
    s = _render_matrix()
    return fitz.Matrix(s, s)


def _proc_engine():
    """子进程内的 OCR 引擎（懒加载，每进程一份）。"""
    global _PROC_ENGINE
    if _PROC_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR
        _PROC_ENGINE = RapidOCR()
    return _PROC_ENGINE


def _ocr_chunk(payload):
    """子进程任务：OCR 一批页，返回 ``[(页下标, 文本, 置信度, 行数, 错误), ...]``。

    形如 ``(pdf_path, [页下标...])``。每个子进程自己打开 PDF、自己渲染，
    因此**不需要跨进程传图片字节**（大页 PNG 有几百 KB～1MB，IPC 很贵）。
    单页失败不影响其它页——错误如实带回去，由父进程汇总。
    """
    pdf_path, indices, progress_path, page_total = payload
    import fitz
    engine = _proc_engine()
    out = []
    doc = fitz.open(pdf_path)
    try:
        for i in indices:
            try:
                page = doc.load_page(i)
                # 2x 缩放（约 144dpi），文字清晰且内存可控
                pix = page.get_pixmap(matrix=_new_matrix(), alpha=False)
                img_bytes = pix.tobytes("png")
                # 大文件逐页释放像素缓冲：pix 常驻会随页数线性推高内存峰值
                del pix
                result, _ = engine(img_bytes)
                del img_bytes
                lines = []
                conf, nlines = _confidence_of(result)
                if result:
                    lines = [item[1] for item in result
                             if isinstance(item, (list, tuple))
                             and len(item) >= 2 and item[1]]
                out.append((i, "\n".join(lines), conf, nlines, ""))
                _write_progress(progress_path, i + 1, page_total)
            except Exception as exc:  # noqa: BLE001 - 单页失败不拖垮整批
                out.append((i, "", 0.0, 0,
                            "%s: %s" % (type(exc).__name__, exc)))
                _write_progress(progress_path, i + 1, page_total)
    finally:
        doc.close()
    return out


def _split_chunks(indices: list[int], workers: int) -> list[list[int]]:
    """把页号切成 ``workers`` 份（连续块，页数相差不超过 1）。

    连续而非轮转：同一进程处理相邻页，PDF 内部对象访问局部性更好。
    均分（余数摊给前几块）而非「每块 ceil」：后者会分出 [4,4,2] 这类
    明显不均的块——OCR 每页耗时相近，块不均直接变成进程空转。
    """
    n = max(1, min(int(workers), len(indices)))
    if n == 1:
        return [list(indices)]
    base, extra = divmod(len(indices), n)
    groups: list[list[int]] = []
    pos = 0
    for i in range(n):
        size = base + (1 if i < extra else 0)
        groups.append(indices[pos:pos + size])
        pos += size
    return groups


def _write_progress(path, page: int, total: int) -> None:
    """写页级进度旁车（原子替换 + 单调保护；失败静默）。

    v2.1.8：并行模式由多个子进程同时写同一旁车——临时名必须按 PID
    唯一，否则互踩；再读旧值做单调保护，防止慢进程覆盖快进程的进度。
    """
    if not path:
        return
    try:
        path = Path(path)
        # 单调保护：只向前推进（慢进程不能把进度拉回去）
        try:
            import json as _json
            old = _json.loads(path.read_text(encoding="utf-8"))
            if int(old.get("page", 0)) >= page:
                return
        except Exception:
            pass
        tmp = Path(str(path) + ".tmp.%d" % __import__("os").getpid())
        tmp.write_text(json.dumps({"page": page, "total": total}),
                       encoding="utf-8")
        import os
        os.replace(str(tmp), str(path))
    except Exception:
        pass


def _merge_page_results(limit: int, results: dict) -> tuple[list[str], list[dict],
                                                            list[dict]]:
    """按页号归并逐页结果，返回 ``(逐页文本, 逐页统计, 逐页错误)``。

    并行返回的顺序**不保证**，必须按页号落位——否则正文与页边界会错位。
    空页也要占位（文本为空串），否则后续按 enumerate 取页号会整体前移。

    v2.1.7 起按页号严格对齐（此前空页不 append，导致其后各页页号前移一位）。
    """
    chunks: list[str] = []
    stats: list[dict] = []
    errors: list[dict] = []
    for idx in range(limit):
        entry = results.get(idx)
        if entry is None:
            chunks.append("")
            stats.append({"page": idx + 1, "confidence": 0.0,
                          "lines": 0, "low": False})
            continue
        text, conf, nlines = entry[0], entry[1], entry[2]
        # 错误在第 4 位（text, conf, nlines, error）
        if len(entry) > 3 and entry[3]:
            errors.append({"page": idx + 1, "error": entry[3]})
        chunks.append(text)
        stats.append({"page": idx + 1, "confidence": conf,
                      "lines": nlines,
                      "low": bool(nlines and conf < _low_conf_page())})
    return chunks, stats, errors


def _ocr_pages(pdf_path: str, limit: int, jobs: int,
               progress_path=None) -> tuple[list[str], list[dict], list[dict]]:
    """跑完 ``limit`` 页，返回 ``(逐页文本, 逐页统计, 逐页错误)``。

    v2.1.7：``jobs > 1`` 时用**进程池**做页级并行（页与页之间完全独立，
    是天然并行点）；任何一环不可用（进程起不来 / 模型加载失败 / 子进程
    导入失败）都**自动退回串行**——并行是加速手段，不是必需条件。
    """
    indices = list(range(limit))
    errors: list[dict] = []

    if jobs > 1 and len(indices) > 1:
        try:
            import concurrent.futures as cf
            groups = _split_chunks(indices, jobs)
            results: dict[int, tuple] = {}
            with cf.ProcessPoolExecutor(max_workers=len(groups)) as pool:
                for part in pool.map(_ocr_chunk,
                                     [(pdf_path, g, progress_path, limit) for g in groups]):
                    for row in part:
                        results[row[0]] = row[1:]
            chunks, stats, page_errors = _merge_page_results(limit, results)
            _write_progress(progress_path, limit, limit)
            return chunks, stats, page_errors + errors
        except Exception as exc:  # noqa: BLE001 - 并行不可用就退回串行
            errors.append({"page": 0,
                           "error": "页级并行不可用，已退回串行：%s" % exc})

    # 串行路径（默认行为，与旧版逐字一致）
    import fitz
    from rapidocr_onnxruntime import RapidOCR
    engine = RapidOCR()
    doc = fitz.open(pdf_path)
    results = {}
    try:
        for i in indices:
            page = doc.load_page(i)
            pix = page.get_pixmap(matrix=_new_matrix(), alpha=False)
            img_bytes = pix.tobytes("png")
            del pix
            result, _ = engine(img_bytes)
            del img_bytes
            lines = []
            conf, nlines = _confidence_of(result)
            if result:
                lines = [item[1] for item in result
                         if isinstance(item, (list, tuple)) and len(item) >= 2 and item[1]]
            results[i] = ("\n".join(lines), conf, nlines)
            _write_progress(progress_path, i + 1, limit)
    finally:
        doc.close()
    chunks, stats, page_errors = _merge_page_results(limit, results)
    return chunks, stats, page_errors + errors


def _load_cleaner():
    """优先复用项目现成的保守清洗器；缺失时退化为最小内置清洗。

    worker 由组件 venv 的 python 执行，sys.path[0] 即本脚本所在 tools/ 目录，
    clean_ocr.py 随包携带（build.spec datas），因此正常都能导入。
    """
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from clean_ocr import clean  # type: ignore
        return clean
    except Exception:
        # 兜底：只做控制字符清理 + 空行折叠，保证任何环境都有基本清洗
        import re

        def _basic_clean(text: str) -> str:
            text = "".join(
                c for c in text
                if c in "\n\r\t" or ord(c) >= 32
            )
            return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
        return _basic_clean


def _confidence_of(result) -> tuple[float, int]:
    """从 RapidOCR 结果算 (平均置信度, 有效行数)；无有效分数返回 (0.0, 0)。"""
    scores: list[float] = []
    for item in result or []:
        if not isinstance(item, (list, tuple)) or len(item) < 3:
            continue
        try:
            score = float(item[2])
        except (TypeError, ValueError):
            continue
        if 0.0 <= score <= 1.0:
            scores.append(score)
    if not scores:
        return 0.0, 0
    return round(sum(scores) / len(scores), 4), len(scores)


def main() -> int:
    if len(sys.argv) < 3:
        print("用法: ocr_worker.py <pdf> <out.txt> [--max-pages N] [--jobs N]",
              file=sys.stderr)
        return 2
    pdf = Path(sys.argv[1])
    out = Path(sys.argv[2])
    max_pages = 0
    if "--max-pages" in sys.argv:
        try:
            max_pages = int(sys.argv[sys.argv.index("--max-pages") + 1])
        except (ValueError, IndexError):
            pass
    # v2.1.7：页级并发数（1 = 串行，与旧版行为完全一致）
    jobs = 1
    if "--jobs" in sys.argv:
        try:
            jobs = max(1, int(sys.argv[sys.argv.index("--jobs") + 1]))
        except (ValueError, IndexError):
            jobs = 1
    if not pdf.is_file():
        print("PDF 不存在：%s" % pdf, file=sys.stderr)
        return 2

    try:
        import fitz  # pymupdf
    except Exception as exc:
        print("缺少 pymupdf：%s" % exc, file=sys.stderr)
        return 3
    try:
        from rapidocr_onnxruntime import RapidOCR
    except Exception as exc:
        print("缺少 rapidocr-onnxruntime：%s" % exc, file=sys.stderr)
        return 3

    try:
        cleaner = _load_cleaner()
        doc = fitz.open(str(pdf))
        total = doc.page_count
        limit = min(total, max_pages) if max_pages > 0 else total
        doc.close()
        # v2.1.7：页级并行（jobs>1 时走进程池；不可用自动退回串行）
        progress_path = Path(str(out) + _PROGRESS_SUFFIX)
        chunks, page_stats, page_errors = _ocr_pages(
            str(pdf), limit, jobs, progress_path)
        raw_text = "\n\n".join(chunks).strip()
        if not raw_text:
            print("OCR 未识别出任何文字", file=sys.stderr)
            return 4
        # v2.1.1：逐页清洗后再拼接，保留真实页边界（清洗会删水印行/折叠空行，
        # 若整篇清洗后再定位页界，字符偏移就失真）。cleaner 是逐行纯函数，
        # 逐页调用与整篇调用的结果逐字等价（空行折叠跨页边界的差异可忽略）。
        page_blocks: list[dict] = []
        for idx, chunk in enumerate(chunks):
            cleaned_page = cleaner(chunk).strip()
            if cleaned_page:
                page_blocks.append({
                    "page": idx + 1,
                    "start": 0,  # 下方统一计算最终文本中的字符偏移
                    "chars": len(cleaned_page),
                    "text": cleaned_page,
                })
        text = "\n\n".join(b["text"] for b in page_blocks).strip()
        if not text:
            print("OCR 清洗后无有效文本", file=sys.stderr)
            return 4
        # 计算每页在最终 text 中的起止字符偏移（供块级锚点使用）
        # find 失败（-1）说明该页文本在最终串里定位不到——宁可这一页不标锚点，
        # 也不能回退到错误偏移（错锚点比没锚点更危险）。
        cursor = 0
        located: list[dict] = []
        for b in page_blocks:
            pos = text.find(b["text"], cursor)
            if pos < 0:
                b["start"] = -1
                b["end"] = -1
                continue
            b["start"] = pos
            b["end"] = pos + len(b["text"])
            cursor = b["end"]
            located.append(b)

        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")

        valid = [p for p in page_stats if p["lines"] > 0]
        avg = (round(sum(p["confidence"] * p["lines"] for p in valid)
                     / sum(p["lines"] for p in valid), 4)
               if valid else 0.0)
        sidecar = {
            "engine": "rapidocr-onnxruntime",
            "pages_total": total,
            "pages_ocr": limit,
            "pages_with_text": len(valid),
            "avg_confidence": avg,
            "low_confidence_pages": [p["page"] for p in valid if p["low"]],
            "low_threshold": _low_conf_page(),
            "cleaned": True,
            # v2.1.1：逐页文本边界（块级锚点用；旧版 worker 无此字段，读方须降级）
            # 只输出定位成功的页——定位失败的页不标锚点（错锚点比没锚点更危险）。
            "page_blocks": [
                {"page": b["page"], "start": b["start"], "end": b["end"],
                 "chars": b["chars"]}
                for b in page_blocks if b["start"] >= 0
            ],
        }
        Path(str(out) + _SIDECAR_SUFFIX).write_text(
            json.dumps(sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0
    except Exception as exc:  # noqa: BLE001 - worker 必须把任何异常落地为退出码
        print("OCR 识别失败：%s" % exc, file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
