"""Generate one static, offline, dependency-free case explorer."""

from common_h import HERE, read
import json, gzip

ALGORITHMS = {
    "logs": "BM25 · лог",
    "error_only": "BM25 · только ERROR/FATAL",
    "first": "BM25 · первая строка",
    "uncapped": "Без ограничения длины",
    "expanded_format": "Больше форматов лога",
    "add_frames": "Лог + кадры",
    "add_types": "Лог + имена исключений",
    "add_headers": "Лог + JVM-заголовки",
    "add_jvm": "Лог + JVM-заголовки + кадры",
    "strict_jvm": "JVM-заголовки + кадры",
    "throw": "Лог + строки исключений",
    "diag": "BM25 · вся диагностика",
    "frame_rank": "Только кадры",
    "priority": "Исключения и ERROR/FATAL",
    "ensemble": "Сумма обратных рангов",
    "locations": "Текст и привязки",
    "calls_rank": "+ локальные вызовы",
    "full": "+ вызовы и потоки данных",
    "shuffled": "Перемешанные связи",
    "chain_full": "С различением цепочек",
    "freq": "История файла",
    "cochange": "Совместные правки",
    "prior_graph": "История и граф",
    "trained_symptom_v2": "Выбор модели по симптому",
    "trained_binding": "Выбор по типу привязки",
    "att_original_calls": "Вложения · исходный ввод с вызовами",
    "att_combined_calls": "Вложения · все строки с вызовами",
    "att_near2_calls": "Вложения · ±2 и вызовы",
    "att_before_calls": "Вложения · две до и вызовы",
    "att_after_calls": "Вложения · две после и вызовы",
    "att_sampled_calls": "Вложения · случайные строки и вызовы",
    "att_original_text": "Вложения · исходный текст",
    "att_near2_text": "Вложения · ±2 и текст",
    "header_text": "Заголовки JVM · привязки",
    "header_calls": "Заголовки JVM · вызовы",
    "loose_text": "Свободный ввод · привязки",
    "loose_calls": "Свободный ввод · вызовы",
    "wide_file": "Вес файла",
    "wide_both": "Двунаправленный обход",
    "wide_rewire": "Переставленные рёбра",
    "lex_w": "Широкий поиск · текст",
    "sham_w": "Текст + ложный обход",
    "local_w": "Широкий + локальные связи",
    "joint_fake": "Локальные + ложный обход",
    "joint_walk": "Локальные + реальный обход",
    "graph_w": "Широкий поиск · граф",
    "graph_w_narrow": "Граф на старых кандидатах",
    "graph_w_mask": "Условно · скрыть прямые методы",
    "lex_w_mask": "Условно · скрыть прямые, текст",
    "special_text": "Условно · только сложные, текст",
    "special_graph": "Условно · только сложные, граф",
}
KEYS = "issue repo fix parent att_base att_additional att_shared att_aligned cue audit_kind audit_note section split signal symptom_v2 label_source symptom patch_kind patch_tags peer_hypothesis distance binding stage cohort hard_clean strict_clean strict_original strict no_token unmodified extra_frame review_v1 review_note targets mapped_files events matched_events routed_events timed frames throw_lines clipped cut_hint request_hint sites matched_stack flow_sites typed_flow_sites code_connected java files parsed_clean bodies calls resolved typed_body pool covered base_text_covered expanded_pool expanded_covered stack_pair_rank line_inside other_rank wide_bm".split()


def run():
    data = read("catalogue.csv.gz")
    keys = KEYS + list(ALGORITHMS)
    assert len(set(keys)) == len(keys)

    def value(x):
        return int(x) if x.isdigit() and len(x) < 13 else x

    def compact(row):
        vals = [value(row.get(key, "")) for key in keys]
        while vals and vals[-1] == "":
            vals.pop()
        return vals

    with gzip.open(HERE / "targets.jsonl.gz") as f:
        targets = {
            r["issue"]: [
                [path, lo, hi, name]
                for path, b, lo, hi, name, flag in r["methods"]
                if flag
            ]
            for r in map(json.loads, f)
        }
    assert all(
        r["targets"] == "" or int(r["targets"]) == len(targets[r["issue"]])
        for r in data
    )
    payload = json.dumps(
        dict(
            keys=keys,
            labels=ALGORITHMS,
            methods=targets,
            rows=[compact(r) for r in data],
        ),
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    (HERE / "apache.html").write_text(
        (HERE / "apache.html.in").read_text().replace("__DATA__", payload)
    )


if __name__ == "__main__":
    run()
