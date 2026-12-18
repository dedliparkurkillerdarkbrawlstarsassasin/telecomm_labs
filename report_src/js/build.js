// Word-отчёт по практическим заданиям 2026.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, BorderStyle, PageBreak, TableOfContents, Header, Footer, PageNumber,
  LevelFormat, TabStopType, VerticalAlign, PageOrientation,
} = require("docx");

const R = path.join(__dirname, "..");
const IMG = path.join(R, "img");
const SIZES = JSON.parse(fs.readFileSync(path.join(R, "sizes.json")));
const OUT = "/Users/tesk/Desktop/telecomm/new/Отчёт_практические_задания_2026.docx";

const FONT = "Times New Roman", MONO = "Courier New";
const BLACK = "000000";
const TEXT_W = 9354;            // A4, поля 30/15 мм: ширина текста в twip
const TEXT_PX = 623;            // то же в пикселях (96 dpi)
const SZ = 28, SZ_T = 24;       // 14 пт текст, 12 пт таблицы
const IND = 709;                // абзацный отступ 1,25 см
const LINE15 = 360;             // полуторный интервал

let figN = 0, tabN = 0, lstN = 0;

// ---------------------------------------------------------------- примитивы
const run = (text, o = {}) => new TextRun({ text, font: o.mono ? MONO : FONT, size: SZ, color: BLACK, ...o, mono: undefined });

function rich(text, base = {}) {
  // **жирный**, `код`
  const parts = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) parts.push(run(text.slice(last, m.index), base));
    const t = m[0];
    if (t.startsWith("**")) parts.push(...rich(t.slice(2, -2), { ...base, bold: true }));
    else parts.push(new TextRun({ text: t.slice(1, -1), font: MONO, size: (base.size || SZ) - 2, color: BLACK }));
    last = m.index + t.length;
  }
  if (last < text.length) parts.push(run(text.slice(last), base));
  return parts;
}

const P = (text, o = {}) => new Paragraph({
  children: rich(text, o.run || {}), alignment: o.align ?? AlignmentType.JUSTIFIED,
  indent: { firstLine: IND }, spacing: { after: 0, line: LINE15, before: 0 }, ...o.p,
});
// Заголовки по ГОСТ 7.32: разделы — «1 Название» с абзацного отступа; структурные элементы — ПРОПИСНЫМИ по центру
function H1(t) {
  const m = t.match(/^Задание (\d+)\. (.*)$/);
  if (m) return new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, indent: { firstLine: IND },
    children: [run(`${m[1]} ${m[2]}`, { bold: true })] });
  return new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, alignment: AlignmentType.CENTER,
    children: [run(t.toUpperCase(), { bold: true })] });
}
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, indent: { firstLine: IND },
  children: [run(t.replace(/^(\d+\.\d+)\.\s/, "$1 "), { bold: true })] });
const H3 = (t) => new Paragraph({ keepNext: true, indent: { firstLine: IND }, spacing: { before: 120, after: 0, line: LINE15 },
  children: [run(t, { bold: true })] });
const bullet = (t) => new Paragraph({ numbering: { reference: "bul", level: 0 }, children: rich(t),
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 0, line: LINE15 } });
const num = (t, ref = "num") => new Paragraph({ numbering: { reference: ref, level: 0 }, children: rich(t),
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 0, line: LINE15 } });

function figure(file, caption, widthFrac = 1) {
  figN++;
  const [w, h] = SIZES[file];
  const width = Math.round(TEXT_PX * widthFrac);
  const height = Math.round(width * h / w);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 240, after: 120 }, keepNext: true,
      children: [new ImageRun({ type: file.endsWith(".png") ? "png" : "jpg", data: fs.readFileSync(path.join(IMG, file)),
        transformation: { width, height }, altText: { title: caption, description: caption, name: file } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240, line: LINE15 },
      children: [run(`Рисунок ${figN} – ${caption}`)] }),
  ];
}

const cellBorder = { style: BorderStyle.SINGLE, size: 4, color: BLACK };
const borders = { top: cellBorder, bottom: cellBorder, left: cellBorder, right: cellBorder };

function table(caption, header, rows, widths, o = {}) {
  tabN++;
  const total = widths.reduce((a, b) => a + b, 0);
  const W = widths.map((w) => Math.round(w / total * TEXT_W));
  W[W.length - 1] += TEXT_W - W.reduce((a, b) => a + b, 0);
  const align = o.align || header.map((_, i) => (i === 0 ? "l" : "r"));
  const mk = (txt, i, isHead, rowOpts = {}) => new TableCell({
    width: { size: W[i], type: WidthType.DXA }, borders, verticalAlign: VerticalAlign.CENTER,
    margins: { top: 20, bottom: 20, left: 80, right: 80 },
    children: [new Paragraph({
      alignment: isHead ? AlignmentType.CENTER : align[i] === "r" ? AlignmentType.RIGHT : align[i] === "c" ? AlignmentType.CENTER : AlignmentType.LEFT,
      children: isHead ? [run(String(txt), { size: o.size || SZ_T })]
        : rich(String(txt), { size: o.size || SZ_T, bold: !!rowOpts.bold }),
    })],
  });
  return [
    new Paragraph({ spacing: { before: 240, after: 0, line: LINE15 }, keepNext: true,
      children: [run(`Таблица ${tabN} – ${caption}`)] }),
    new Table({
      width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: W,
      rows: [
        new TableRow({ tableHeader: true, children: header.map((t, i) => mk(t, i, true)) }),
        ...rows.map((r) => {
          const opts = r.opts || {};
          const cells = r.cells || r;
          return new TableRow({ cantSplit: true, children: cells.map((t, i) => mk(t, i, false, { bold: opts.bold })) });
        }),
      ],
    }),
    new Paragraph({ spacing: { after: 120 }, children: [] }),
  ];
}

function code(text, title) {
  lstN++;
  const lines = text.replace(/\n$/, "").split("\n");
  const out = [new Paragraph({ keepNext: true, spacing: { before: 240, after: 60, line: LINE15 },
    children: [run(`Листинг ${lstN} – ${title}`)] })];
  const bx = { style: BorderStyle.SINGLE, size: 4, color: BLACK, space: 4 };
  lines.forEach((ln, i) => out.push(new Paragraph({
    keepNext: i < lines.length - 1, keepLines: true, spacing: { after: 0, line: 240 },
    border: { left: bx, right: bx, ...(i === 0 ? { top: bx } : {}), ...(i === lines.length - 1 ? { bottom: bx } : {}) },
    children: [new TextRun({ text: ln.length ? ln : " ", font: MONO, size: 17, color: BLACK })],
  })));
  out.push(new Paragraph({ spacing: { after: 120 }, children: [] }));
  return out;
}

function callout(title, text) {
  return new Paragraph({ alignment: AlignmentType.JUSTIFIED, indent: { firstLine: IND },
    spacing: { after: 0, line: LINE15 }, children: [run(title + " ", { bold: true }), ...rich(text)] });
}

const rd = (f) => {
  const [h, ...r] = fs.readFileSync(path.join(R, "data", f), "utf8").trim().split("\n");
  const keys = h.split(",");
  return r.map((l) => Object.fromEntries(l.split(",").map((v, i) => [keys[i], v])));
};
const ru = (x, d = 1) => Number(x).toLocaleString("ru-RU", { minimumFractionDigits: d, maximumFractionDigits: d });

// ---------------------------------------------------------------- данные
const bench = fs.readFileSync("/Users/tesk/Desktop/telecomm/new/task1/results/bench.csv", "utf8").trim().split("\n").slice(1)
  .map((l) => l.split(",")).map(([p, n, reps, ms, us, cps, tms]) => ({ p, n: +n, reps: +reps, ms: +ms, us: +us, tms: +tms }));
const g = (p, n) => bench.find((b) => b.p === p && b.n === n);
const perCall = (p) => { const v = bench.filter((b) => b.p === p); return v.reduce((a, b) => a + b.ms / b.n, 0) / v.length; };
const cellT = (p, n) => {
  const b = g(p, n);
  if (b) return ru(b.ms / 1000, b.ms < 10000 ? 2 : 1) + " с";
  const t = perCall(p) * n / 1000;
  return `≈ ${ru(t, 0)} с*`;
};

const hist = rd("hist28282.csv");
const origin = rd("origin.csv");
const age = rd("age.csv");
const dur = rd("dur.csv");
const debt = rd("debt.csv");
const totals = rd("totals.csv");
const eav = rd("eav_view.csv");
const fill = rd("eav_fill.csv");

// ---------------------------------------------------------------- титульный лист
const C = (t, o = {}) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0, line: o.line ?? 276, before: o.before ?? 0 },
  children: [run(t, o.r || {})] });
const title = [
  C("Министерство науки и высшего образования Российской Федерации"),
  C("Федеральное государственное автономное образовательное учреждение высшего образования"),
  C("«Национальный исследовательский Нижегородский государственный университет"),
  C("им. Н. И. Лобачевского»"),
  C("ОТЧЁТ", { before: 2200, r: { bold: true, size: 32 } }),
  C("по практическим заданиям", { before: 120, r: { bold: true } }),
  C("по дисциплине «Управление системами телекоммуникаций»", { before: 120 }),
  ...[["Выполнил:", 1400], ["студент группы 3824Б1ПР3", 0], ["Еркулов Сергей Дмитриевич", 0], ["______________ (подпись)", 120],
     ["Проверил:", 360], ["Шапошников Дмитрий Евгеньевич", 0], ["______________ (подпись)", 120]].map(([t, before]) =>
    new Paragraph({ indent: { left: 5100 }, spacing: { before, after: 0, line: 276 }, children: [run(t)] })),
  C("Нижний Новгород", { before: 1200 }),
  C("2026"),
];

const toc = [
  new Paragraph({ pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { after: 240 }, children: [run("СОДЕРЖАНИЕ", { bold: true })] }),
  new TableOfContents("СОДЕРЖАНИЕ", { hyperlink: true, headingStyleRange: "1-2" }),
];

// ---------------------------------------------------------------- введение
const intro = [
  H1("Введение"),
  P("Отчёт описывает выполнение пяти практических заданий курса. Задания 1–4 выполнены на SQL в PostgreSQL [1] на учебной базе `telecomm`. Задание 5 — веб-приложение для оценки пропускной способности сети передачи данных (СПД) методами линейного программирования."),
  ...table("Среда выполнения", ["Компонент", "Значение"], [
    ["СУБД", "PostgreSQL 14.15 (Homebrew), отдельный кластер на порту 5440"],
    ["Исходные данные", "дамп курса `telecomm_source_data_2026.sql`"],
    ["Приложение (задание 5)", "Python 3.13, SciPy 1.18 (HiGHS), psycopg 3, HTML + SVG"],
    ["Оборудование", "macOS, Apple Silicon"],
  ], [3, 7], { align: ["l", "l"] }),
  P("Исходная база содержит 25 893 абонента, три тарифа и пустую таблицу звонков. Дамп также включает три процедуры генерации звонков и представления `cust_age` и `v_cust_age_money`."),
  ...table("Тарифы", ["Тариф", "Абонентская плата, руб.", "Минут в пакете", "Минута сверх пакета, руб.", "Абонентов"], [
    ["Maxi", "500,00", "300", "1,00", "6 535"], ["Middle", "200,00", "150", "2,00", "12 945"], ["Mini", "0,00", "0", "10,00", "6 413"],
  ], [2, 3, 2.4, 3, 2]),
  ...figure("schema_db.png", "Структура базы данных для заданий 1–4: таблицы из дампа и добавленные в ходе работы", 1),
];

// ---------------------------------------------------------------- задание 1
const t1rows = [50000, 100000, 200000, 500000, 1000000].map((n) => [
  n.toLocaleString("ru-RU"), ...["generate_calls", "generate_calls_2", "generate_calls_3", "generate_calls_arr"].map((p) => cellT(p, n))]);
t1rows.push({ cells: ["мкс на звонок", ...["generate_calls", "generate_calls_2", "generate_calls_3", "generate_calls_arr"].map((p) => ru(perCall(p) * 1000, 1))], opts: { bold: true } });

const task1 = [
  H1("Задание 1. Время генерации звонков и формирования итоговых показателей"),
  H2("1.1. Постановка"),
  P("Нужно развернуть базу, генерировать звонки процедурой с числом звонков в качестве параметра и набрать статистику времени для 50 000, 100 000, 200 000, 500 000 и 1 000 000 звонков. По названию задания замеряется также время формирования итоговых показателей абонентов."),
  H2("1.2. Что сделано"),
  num("Замерены три процедуры из дампа: `generate_calls`, `generate_calls_2`, `generate_calls_3`.", "n1"),
  num("Написана своя процедура `generate_calls_arr` — без цикла и без курсоров.", "n1"),
  num("Процедура `bench(proc, n, rep)` очищает `calls`, генерирует звонки, строит итоги абонентов и записывает оба времени в журнал `bench_runs`.", "n1"),
  num("Итоги абонентов хранятся в таблице `cust_call_totals`: число и минуты исходящих и входящих звонков, средняя длительность, минуты сверх пакета и начисления за 16 месяцев.", "n1"),
  num("Замеры шли в отдельной копии базы `telecomm_bench`, чтобы не мешать заданиям 2–4.", "n1"),
  H2("1.3. Своя процедура генерации"),
  P("Идентификаторы абонентов один раз читаются в массив. Случайный абонент — это элемент массива по случайному индексу, доступ к нему занимает O(1). Все звонки вставляются одним `INSERT … SELECT` по `generate_series`."),
  ...code(`CREATE OR REPLACE PROCEDURE generate_calls_arr(IN number_calls integer)
LANGUAGE plpgsql AS $$
DECLARE
    ids integer[];
    n   integer;
BEGIN
    SELECT array_agg(cust_id) INTO ids FROM cust;
    n := cardinality(ids);
    INSERT INTO calls (tmp_number, cust_from, cust_to, call_time, duration)
    SELECT g,
           ids[1 + floor(random() * n)::int],
           ids[1 + floor(random() * n)::int],
           '2022-01-01'::timestamp + INTERVAL '1 sec' * (random() * 41817600),
           random() * 25 + 1
      FROM generate_series(1, number_calls) AS g;
END;
$$;`, "task1/01_objects.sql"),
  H2("1.4. Результаты"),
  P("Новая процедура генерирует 1 млн звонков за 4,6 с, что примерно в 250 раз быстрее исходной. Итоги абонентов по 1 млн звонков строятся меньше чем за 1 с. Подробные результаты приведены в таблицах 3–5 и на рисунках 2–3."),
  ...table("Время генерации звонков", ["Звонков", "generate_calls", "generate_calls_2", "generate_calls_3", "generate_calls_arr"], t1rows, [2.2, 2.2, 2.2, 2.2, 2.4]),
  P("* Не замерено, а рассчитано по среднему времени на звонок, полученному на 50–200 тыс. Прогон двух самых медленных процедур на 500 тыс. и 1 млн занял бы ещё около часа. Время на звонок на трёх замеренных объёмах постоянно (1 155–1 170 мкс), то есть рост строго линейный. `generate_calls_arr` замерена трижды на каждом объёме, в таблице — среднее.", { run: { size: 24 } }),
  ...figure("t1_time.png", "Время генерации от числа звонков (обе оси логарифмические)"),
  ...figure("t1_percall.png", "Время на один звонок и отношение к новой процедуре"),
  ...table("Формирование итоговых показателей абонентов (build_cust_totals, 25 893 строки)", ["Звонков", "50 тыс.", "100 тыс.", "200 тыс.", "500 тыс.", "1 млн"],
    [["Время, с", "0,12–0,15", "0,15–0,21", "0,21–0,31", "0,41–0,54", "0,58–0,88"]], [2, 1.6, 1.6, 1.6, 1.6, 1.6]),
  ...table("Средние итоги абонента по тарифам (1 млн звонков, 16 месяцев)", ["Тариф", "Абонентов", "Исходящих звонков", "Минут исходящих", "Начислено, руб."],
    totals.map((r) => [r.tariff, (+r.n).toLocaleString("ru-RU"), ru(r.calls_out), ru(r.min_out), ru(r.charge, 2)]), [2, 2, 2.4, 2.4, 2.4]),
  H2("1.5. Выводы"),
  bullet("**Время генерации растёт линейно** у всех процедур. Различаются они стоимостью одного звонка — в 250 раз."),
  bullet("**`generate_calls` и `generate_calls_2` одинаково медленные.** Один `INSERT` вместо цикла ничего не даёт: `random_cust()` всё равно вызывается для каждой строки. Каждый вызов открывает курсор, выполняет `SELECT COUNT(*)` по всей таблице и `FETCH RELATIVE` в среднем на полтаблицы. Это O(N) на выбор абонента, около 0,58 мс."),
  bullet("**`generate_calls_3` в 7,5 раза быстрее:** курсор и `COUNT(*)` выполняются один раз, но `FETCH ABSOLUTE` всё равно перематывает курсор."),
  bullet("**`generate_calls_arr` в 33 раза быстрее `generate_calls_3`:** выбор абонента — обращение к элементу массива, вставка — одна операция над множеством строк."),
  bullet("**Итоги абонентов строятся быстро:** меньше секунды на 1 млн звонков, в 5–8 раз быстрее самой быстрой генерации."),
  H3("Ошибки в исходных процедурах"),
  callout("random_cust().", "Выражение `(random() * count + 1)::integer` с вероятностью ≈ 0,5/25 893 даёт `count + 1`. `FETCH RELATIVE` за конец таблицы возвращает пустую запись, и звонок получает `NULL` вместо абонента. Проверено: `FETCH RELATIVE 25894` → `NULL`. На 1 млн звонков это около 19 звонков с пустым абонентом в каждом из полей."),
  callout("generate_calls_3.", "Позиция `(random() * (cnum − 20) + 1)::integer` не превышает 25 874, поэтому последние 19 абонентов в порядке курсора никогда не получают звонков."),
  P("В `generate_calls_arr` обе ошибки исключены: индекс `1 + floor(random() * n)` всегда лежит в диапазоне 1…n."),
];

// ---------------------------------------------------------------- задание 2
const task2 = [
  H1("Задание 2. Платежи и процедура подсчёта баланса"),
  H2("2.1. Структура данных"),
  ...table("Изменения схемы", ["Объект", "Поля / назначение"], [
    ["cust (новые поля)", "`period_start date` — начало текущего 30-дневного периода; `balance numeric(14,2)` — баланс на эту дату (отрицательный = задолженность)"],
    ["payments", "`id_payment serial`, `cust_id`, `pay_time timestamp`, `amount > 0`; индекс (cust_id, pay_time)"],
    ["balance_history", "по строке на закрытый период: баланс до, абонентская плата, минуты, сверхлимит, оплачено, баланс после, долг"],
    ["индекс calls_from_time_idx", "(cust_from, call_time) — быстрый подсчёт минут абонента за период"],
  ], [3, 7], { align: ["l", "l"] }),
  H2("2.2. Алгоритм balance_calc"),
  P("Процедура принимает код абонента и, необязательно, «текущий момент» `p_as_of` (по умолчанию `now()`). Второй параметр нужен только для демонстрации: звонки в базе — за 2022–2023 годы."),
  ...figure("flow_balance.png", "Блок-схема процедуры balance_calc", 0.78),
  ...code(`WHILE p_start + 30 <= p_as_of::date LOOP
    p_end := p_start + 30;
    SELECT COALESCE(sum(duration), 0) INTO mins  FROM calls
     WHERE cust_from = p_cust_id AND call_time >= p_start AND call_time < p_end;
    SELECT COALESCE(sum(amount), 0)   INTO paid  FROM payments
     WHERE cust_id = p_cust_id AND pay_time >= p_start AND pay_time < p_end;
    over_c := GREATEST(mins - c.free_minutes, 0) * c.min_fee;
    INSERT INTO balance_history (...) VALUES (...);
    bal     := bal + paid - c.month_fee - over_c;
    p_start := p_end;
END LOOP;`, "task2/02_balance_calc.sql — ядро процедуры"),
  bullet("`SELECT … FOR UPDATE` блокирует строку абонента: два параллельных вызова не посчитают один период дважды."),
  bullet("Если период не завершён, процедура выводит сообщение и **ничего не меняет**."),
  bullet("Если завершилось несколько периодов подряд, все закрываются за один вызов, каждый — отдельной строкой истории."),
  H2("2.3. Демонстрация на одном абоненте"),
  P("Тестовые платежи: в каждом периоде абонент с вероятностью 85 % вносит сумму около абонентской платы (для Mini — 50–400 руб.) с разбросом ±40 %. Всего 351 943 платежа."),
  ...table("Вызовы balance_calc для абонента 28282 (тариф Maxi)", ["Вызов", "Результат"], [
    ["balance_calc(28282, '2022-01-20')", "период не завершён — баланс 0,00 без изменений"],
    ["balance_calc(28282, '2022-02-05')", "закрыт 1 период: начислено 500, оплачено 340, баланс −160,00"],
    ["повторно в тот же день", "второй период ещё идёт — без изменений"],
    ["balance_calc(28282, '2023-05-01')", "закрыто ещё 15 периодов, баланс −160,00 → +20,00"],
    ["balance_calc(-1, …)", "ошибка «Абонент -1 не найден»"],
  ], [4.2, 5.8], { align: ["l", "l"] }),
  ...figure("t2_periods.png", "Абонент 28282: начисления и платежи по периодам"),
  ...figure("t2_balance.png", "Абонент 28282: баланс после каждого периода"),
  H2("2.4. Пересчёт всех абонентов"),
  P("`balance_calc_all('2023-05-01')` пересчитал 25 893 абонента за 6,2 с."),
  ...table("Итоги по тарифам на 01.05.2023", ["Тариф", "Абонентов", "Должников", "Средний баланс, руб.", "Общий долг, руб."],
    debt.map((r) => [r.tariff, (+r.custs).toLocaleString("ru-RU"), (+r.debtors).toLocaleString("ru-RU"), ru(r.avg_balance, 2), ru(r.total_debt, 2)]), [2, 2, 2, 2.6, 2.8]),
  ...figure("t2_debt.png", "Доля должников и общая задолженность по тарифам"),
  P("Должников много, потому что в тестовых данных абонент в среднем вносит 85 % начисленного. Больше всех задолжали абоненты Mini: у них каждая минута платная, 10 руб., а платят они наугад."),
  callout("Проверка.", "У всех 25 893 абонентов баланс в `cust` совпадает с последней записью `balance_history`: 0 расхождений."),
];

// ---------------------------------------------------------------- задание 3
const task3 = [
  H1("Задание 3. EAV-шаблон для абонентов"),
  H2("3.1. Архитектура"),
  P("Шаблон Entity – Attribute – Value позволяет добавлять абонентам новые характеристики без изменения структуры таблиц."),
  ...figure("t3_eav.png", "EAV: сущность, атрибуты, значения и сводное представление"),
  ...table("Таблицы EAV", ["Роль", "Таблица", "Ключевые поля"], [
    ["Entity", "cust (существующая)", "cust_id"],
    ["Attribute", "cust_attr", "attr_id, attr_name (уникальное, [a-z][a-z0-9_]*), data_type ∈ {text, integer, numeric, date, boolean}, descr"],
    ["Value", "cust_attr_value", "PK (cust_id, attr_id), value text, updated_at"],
  ], [1.6, 2.6, 5.8], { align: ["l", "l", "l"] }),
  H2("3.2. Процедуры"),
  P("`add_attribute(name, type, descr)` добавляет атрибут и выдаёт понятные ошибки при дубликате имени или недопустимом типе."),
  P("`set_attr_value(cust_id, attr, value)` проверяет, что атрибут и абонент существуют, и приводит значение к типу атрибута. Ошибка приведения превращается в понятное сообщение. Значение сохраняется в нормализованном виде (`'0050'` → `'50'`, `'yes'` → `'true'`). Если значение уже было, оно обновляется."),
  ...code(`BEGIN
    EXECUTE format('SELECT ($1)::%s::text', a.data_type) INTO v USING p_value;
EXCEPTION WHEN others THEN
    RAISE EXCEPTION 'Значение "%" не подходит для атрибута "%" типа %',
        p_value, a.attr_name, a.data_type;
END;
INSERT INTO cust_attr_value (cust_id, attr_id, value)
VALUES (p_cust_id, a.attr_id, v)
ON CONFLICT (cust_id, attr_id) DO UPDATE SET value = EXCLUDED.value, updated_at = now();`, "task3/01_eav.sql — проверка типа и upsert"),
  H2("3.3. Представление через CROSSTAB"),
  P("Используется форма `crosstab(source_sql, category_sql)` расширения tablefunc [2] с двумя аргументами. Форма с одним аргументом сдвигает значения влево, если у абонента пропущен атрибут, а в EAV пропуски — норма. Во внешнем `SELECT` значения приводятся к своим типам."),
  ...code(`CREATE OR REPLACE VIEW v_cust_attrs AS
SELECT ct.cust_id, c.cname, c.tariff, ct.city, ct.device,
       ct.data_gb::integer AS data_gb, ct.contract_date::date AS contract_date,
       ct.roaming::boolean AS roaming
  FROM crosstab(
         $q$ SELECT v.cust_id, a.attr_name, v.value
               FROM cust_attr_value v JOIN cust_attr a USING (attr_id)
              ORDER BY 1 $q$,
         $q$ VALUES ('city'),('device'),('data_gb'),('contract_date'),('roaming') $q$
       ) AS ct(cust_id integer, city text, device text, data_gb text,
               contract_date text, roaming text)
  JOIN cust c USING (cust_id);`, "task3/02_fill_and_view.sql"),
  ...table("Фрагмент представления v_cust_attrs", ["cust_id", "cname", "tariff", "city", "device", "data_gb", "contract_date", "roaming"],
    eav.slice(0, 5).map((r) => [r.cust_id, r.cname, r.tariff, r.city || "—", r.device || "—", r.data_gb || "—", r.contract_date || "—", r.roaming || "—"]),
    [1.1, 1.3, 1.1, 1.8, 1.9, 1.2, 2.0, 1.3], { size: 20, align: ["l", "l", "l", "l", "l", "r", "l", "c"] }),
  ...figure("t3_fill.png", "Заполненность атрибутов (через set_attr_value, у каждого атрибута своя доля)"),
  H2("3.4. Проверки"),
  bullet("Новый атрибут `loyalty_level` добавлен вызовом процедуры, без `ALTER TABLE` — ради этого EAV и нужен."),
  bullet("Отклонены: «много» в числовом атрибуте, несуществующий атрибут, дубликат `city`, тип `float`."),
  bullet("Строк в представлении — 25 861, ровно столько абонентов имеют хотя бы одно значение."),
];

// ---------------------------------------------------------------- задание 4
const task4 = [
  H1("Задание 4. Вариационные ряды"),
  P("Все три ряда — представления. В каждом: `n_i` — частота, `w_i` — относительная частота (%), `cum_n` и `cum_w` — накопленные частота и относительная частота. Накопленные значения считаются оконными функциями `sum(...) OVER (ORDER BY ...)`."),
  H2("4.1. По национальности — v_var_origin"),
  P("Атрибутивный ряд из 206 значений `origin`, упорядочен по убыванию частоты."),
  ...table("Первые 10 значений ряда по национальности", ["Ранг", "origin", "n_i", "w_i, %", "cum_n", "cum_w, %"],
    origin.slice(0, 10).map((r) => [r.rank, r.origin, (+r.n_i).toLocaleString("ru-RU"), ru(r.w_i, 2), (+r.cum_n).toLocaleString("ru-RU"), ru(r.cum_w, 2)]),
    [1, 2.8, 1.5, 1.5, 1.5, 1.7], { align: ["c", "l", "r", "r", "r", "r"] }),
  ...figure("t4_origin.png", "15 самых частых национальностей: доля и накопленная доля"),
  P("Пять самых частых значений покрывают половину абонентов (50,1 %), пятнадцать — 81,2 %. Остальная 191 национальность делит оставшиеся 19 %."),
  H2("4.2. По возрастным категориям — v_var_age"),
  P("Интервальный ряд по готовому представлению `cust_age` из дампа. Границы категорий лежат в таблице `age_groups`: их можно привести к примеру с занятия, не меняя представление."),
  ...table("Ряд по возрастным категориям", ["Категория", "n_i", "w_i, %", "cum_n", "cum_w, %"],
    age.map((r) => [r.age_group, (+r.n_i).toLocaleString("ru-RU"), ru(r.w_i, 2), (+r.cum_n).toLocaleString("ru-RU"), ru(r.cum_w, 2)]), [3, 1.7, 1.7, 1.7, 1.9]),
  ...figure("t4_age.png", "Распределение абонентов по возрастным категориям"),
  P("Возраст — от 19 до 76 лет, распределён практически равномерно, около 450 человек на каждый год. Поэтому десятилетние категории почти равны, а крайние отличаются только шириной: «до 25» охватывает 6 лет, «65 и старше» — 12."),
  H2("4.3. По средней продолжительности звонка — v_var_avg_duration"),
  P("Для каждого абонента считается средняя длительность его исходящих звонков (по 1 млн звонков), затем значения группируются в интервалы по 1 минуте."),
  ...table("Ряд по средней продолжительности звонка", ["Интервал, мин", "Середина", "n_i", "w_i, %", "cum_n", "cum_w, %"],
    dur.map((r) => [r.interval_min.replace(".", ","), ru(r.midpoint, 1), (+r.n_i).toLocaleString("ru-RU"), ru(r.w_i, 2), (+r.cum_n).toLocaleString("ru-RU"), ru(r.cum_w, 2)]),
    [2, 1.5, 1.5, 1.5, 1.5, 1.6], { align: ["l", "r", "r", "r", "r", "r"] }),
  P("Среднее значение ряда – 13,51 мин, среднеквадратическое отклонение – 1,21 мин, модальный интервал – [13; 14)."),
  ...figure("t4_duration.png", "Гистограмма средней длительности звонка и нормальное приближение"),
  callout("Почему колокол?", "Длительность одного звонка распределена равномерно (1–26 мин, СКО ≈ 7,2). У абонента в среднем 1 000 000 / 25 893 ≈ 38,6 звонка, и по центральной предельной теореме их среднее близко к нормальному с СКО ≈ 7,2 / √38,6 ≈ 1,16. С поправкой Шеппарда на группировку по 1 минуте: √(1,16² + 1/12) ≈ 1,20 — совпадает с полученными 1,21."),
  P("Проверка: сумма частот каждого ряда равна 25 893 — у всех абонентов есть исходящие звонки."),
];

// ---------------------------------------------------------------- задание 5
const task5 = [
  H1("Задание 5. Приложение оценки пропускной способности СПД"),
  H2("5.1. Платформа и архитектура"),
  P("Веб-приложение из трёх частей. Сервер написан на стандартной библиотеке Python (`http.server`), данные хранятся в PostgreSQL в той же базе `telecomm`, задачи линейного программирования решает SciPy (решатель HiGHS) [3]. Интерфейс — одна HTML-страница со схемой сети на SVG, без внешних JavaScript-библиотек."),
  ...figure("t5_arch.png", "Архитектура приложения"),
  ...table("Требования и их реализация", ["Требование", "Реализация"], [
    ["Ввод / загрузка топологии", "генератор трёхуровневой сети (шлюзы → транзитные → доступ, средняя степень ≈ 3, каждый узел доступа подключён к двум транзитным); импорт и экспорт JSON; добавление и удаление узлов, линий, абонентов"],
    ["Отображение", "SVG-схема: форма узла — его тип, толщина линии — пропускная способность, цвет — загрузка; узлы перетаскиваются мышью"],
    ["Ввод / изменение параметров", "пропускные способности линий, производительность узлов, каналы шлюзов, скорости тарифов, индивидуальные скорости абонентов; всё хранится в БД"],
    ["Расчёт оценки сети", "оптимистическая и реалистическая оценки, максимальный суммарный поток, узкие места по двойственным оценкам, история в net_calc"],
  ], [3, 7], { align: ["l", "l"] }),
  H2("5.2. Математическая модель"),
  P("Весь трафик идёт из Интернета через шлюзы к абонентам, поэтому достаточно однопродуктовой потоковой модели: любой допустимый поток раскладывается на пути «Интернет → шлюз → … → узел доступа → абонент»."),
  ...figure("t5_model.png", "Сеть и ограничения модели"),
  ...table("Переменные и ограничения задачи ЛП", ["Элемент", "Формула", "Смысл"], [
    ["Канал шлюза g", "0 ≤ u_g ≤ uplink_g", "вход из Интернета ограничен внешним каналом"],
    ["Линия (a, b)", "f_ab + f_ba ≤ c_ab", "линия неориентированная, потоки в обе стороны делят ёмкость"],
    ["Узел v", "u_v + Σ f_(*→v) ≤ S_v", "производительность узла"],
    ["Баланс узла v", "u_v + Σ f_(*→v) = Σ f_(v→*) + Σ y_s", "сколько пришло, столько ушло дальше или абонентам"],
    ["Абонент s", "min_s ≤ y_s ≤ max_s", "договорный минимум (если учитывается) и тарифная скорость"],
  ], [2.2, 3.8, 4], { align: ["l", "l", "l"] }),
  ...table("Скорости по тарифам (net_tariff_speed), Мбит/с", ["Тариф", "Максимальная", "Гарантированная"], [["Mini", "20", "2"], ["Middle", "50", "5"], ["Maxi", "100", "10"]], [3, 3.5, 3.5]),
  H3("Оценки сети"),
  num("**Максимальный суммарный поток** — `max Σ y_s`. Заодно проверяется выполнимость договоров: если минимумы недостижимы, статус `infeasible`.", "n5"),
  num("**Оптимистическая оценка** — для каждого абонента отдельно `max y_s`, остальные получают только минимум. Это скорость, которую абонент получит в свободной сети. Оценка сети — наименьшая по абонентам доля `max y_s / max_s`. Решается столько задач ЛП, сколько абонентов.", "n5"),
  num("**Реалистическая оценка** — все абоненты активны одновременно: `max k` при `y_s ≥ k · max_s`, `k ≤ 1`. Это доля тарифной скорости, которую сеть гарантирует каждому. Затем при найденном `k` максимизируется суммарный поток, и по нему раскрашивается схема.", "n5"),
  num("**Узкие места** — ограничения задачи для `k` с ненулевой двойственной оценкой (теневой ценой). Для каждого показано, на сколько процентных пунктов вырастет `k` при добавлении 100 Мбит/с.", "n5"),
  H2("5.3. Интерфейс"),
  ...figure("app_main.jpg", "Главный экран: сеть после расчёта и панель результатов"),
  P("На рисунке — сгенерированная сеть: 3 шлюза, 8 транзитных узлов, 12 узлов доступа, 37 линий, 80 абонентов, суммарный запрос 4 080 Мбит/с. Реалистическая оценка `k = 62,5 %`. Единственное узкое место — узел доступа A8: его производительность 400 Мбит/с, а 11 подключённых абонентов запрашивают 640 Мбит/с, 400 / 640 = 62,5 %. Добавление 100 Мбит/с узлу A8 дало бы +15,6 п.п. (100 / 640)."),
  ...figure("app_node.jpg", "Параметры узла доступа A8 и его абоненты"),
  ...figure("app_history.jpg", "История расчётов"),
  H2("5.4. Пример: как двойственные оценки находят узкое место"),
  P("Демонстрационная сеть `task5/examples/network_demo.json`: 23 узла, 37 линий, 80 абонентов, суммарный запрос 4 510 Мбит/с."),
  ...table("Два последовательных расчёта", ["Шаг", "Max Σ, Мбит/с", "k", "Узкое место"], [
    ["исходная сеть", "3 500", "77,6 %", "каналы всех трёх шлюзов: 3 500 / 4 510 = 77,6 %; +100 Мбит/с дают +2,22 п.п."],
    ["канал G1: 1 300 → 3 000", "4 300", "77,8 %", "узел A8: 350 Мбит/с на запрос 450, 350 / 450 = 77,8 %; +100 Мбит/с дают +22,2 п.п."],
  ], [2.4, 1.6, 1.2, 4.8], { align: ["l", "r", "r", "l"] }),
  P("Расширение внешнего канала подняло суммарный поток на 800 Мбит/с, но гарантированная всем доля почти не изменилась: теперь её держит конкретный узел доступа, и приложение его называет. Если поднять гарантированную скорость Maxi до 95 Мбит/с, расчёт с учётом договоров вернёт «невыполнимо», без их учёта — `k = 77,8 %`."),
  H2("5.5. Проверка"),
  ...table("Юнит-тесты модели (tests/test_model.py) — все 10 проходят", ["Тест", "Сеть", "Ожидание"], [
    ["узкое место — линия", "шлюз —60— доступ, 2 × 50 Мбит/с", "max Σ = 60, k = 0,6"],
    ["минимум других", "линия 40, минимумы по 5", "оптимистическая 35; без минимумов — 40"],
    ["канал шлюза", "uplink 20", "max Σ = 20, k = 0,2, узкое место — канал"],
    ["производительность узла", "S доступа = 40", "max Σ = 40, узкое место — узел"],
    ["невыполнимые договоры", "минимумы 40 + 40 на линии 60", "infeasible"],
    ["ограничений нет", "линия 1 000", "k = 1, узких мест нет"],
    ["параллельные пути", "два пути по 30", "max Σ = 60"],
    ["встречный поток", "доступ только через шлюз 2, uplink 10 + линия от шлюза 1", "max Σ = 60"],
    ["валидация", "абонент на транзитном узле", "invalid"],
    ["генератор", "3 / 8 / 12 узлов", "связна, средняя степень 2,5–3,5, у доступа ≥ 2 линий"],
  ], [2.6, 4, 3.4], { align: ["l", "l", "l"] }),
  callout("Важно.", "Модель составлена по общему смыслу задания, без конспекта ноябрьских занятий. Обозначения и состав ограничений нужно сверить с конспектом. Все ограничения собраны в функции `_build` в `task5/netcalc/model.py`."),
];

// ---------------------------------------------------------------- заключение и декларация
const outro = [
  H1("Заключение"),
  ...table("Итоги", ["Задание", "Результат"], [
    ["1. Генерация звонков", "замерены 4 процедуры на 5 объёмах; своя процедура в 250 раз быстрее исходной (4,6 с на 1 млн); найдены 2 ошибки в исходных процедурах"],
    ["2. Платежи и баланс", "таблица payments, процедура balance_calc с историей периодов; пересчёт 25 893 абонентов за 6,2 с, 0 расхождений"],
    ["3. EAV", "справочник атрибутов с типами, процедуры с проверкой типа, представление на crosstab с пропусками"],
    ["4. Вариационные ряды", "три представления с частотами и накопленными частотами; ряд длительностей объяснён ЦПТ"],
    ["5. Приложение СПД", "веб-приложение: генерация и редактирование сети, оптимистическая и реалистическая оценки, узкие места по двойственным оценкам, 10 тестов"],
  ], [2.8, 7.2], { align: ["l", "l"] }),
  ...table("Состав сдаваемых файлов (папка new/)", ["Путь", "Содержимое"], [
    ["task1/", "01_objects.sql, 02_bench.sql, run.sh, make_chart.py, results/ (bench.csv, bench.log, gen_time.svg)"],
    ["task2/", "01_schema.sql, 02_balance_calc.sql, 03_demo.sql, run.sh, results/demo.log"],
    ["task3/", "01_eav.sql, 02_fill_and_view.sql, 03_demo.sql, run.sh, results/demo.log"],
    ["task4/", "01_views.sql, 02_demo.sql, run.sh, results/demo.log"],
    ["task5/", "app.py, schema.sql, netcalc/, static/index.html, tests/, examples/, README.md"],
    ["корень", "README.md, REPORT.md, AI_DECLARATION.md, pg.sh"],
  ], [2, 8], { align: ["l", "l"] }),
  H1("Список использованных источников"),
  ...[
    "PostgreSQL 14 Documentation [Электронный ресурс] / The PostgreSQL Global Development Group. – URL: https://www.postgresql.org/docs/14/ (дата обращения: 18.12.2026).",
    "PostgreSQL 14 Documentation. tablefunc – functions that return tables (crosstab and others) [Электронный ресурс]. – URL: https://www.postgresql.org/docs/14/tablefunc.html (дата обращения: 18.12.2026).",
    "SciPy API Reference. scipy.optimize.linprog [Электронный ресурс]. – URL: https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linprog.html (дата обращения: 18.12.2026).",
    "Psycopg 3 Documentation [Электронный ресурс]. – URL: https://www.psycopg.org/psycopg3/docs/ (дата обращения: 18.12.2026).",
  ].map((t) => num(t, "src")),
];

// ---------------------------------------------------------------- документ
const hStyle = (outlineLevel) => ({ run: { font: FONT, size: SZ, bold: true, color: BLACK },
  paragraph: { spacing: { before: 240, after: 240, line: LINE15 }, keepNext: true, keepLines: true, outlineLevel } });
const PAGE = { size: { width: 11906, height: 16838 },
  margin: { top: 1134, bottom: 1134, left: 1701, right: 851, header: 567, footer: 567 } };

const doc = new Document({
  features: { updateFields: true },
  creator: "Еркулов Сергей Дмитриевич",
  title: "Отчёт по практическим заданиям 2026",
  styles: {
    default: { document: { run: { font: FONT, size: SZ, color: BLACK }, paragraph: { spacing: { line: LINE15 } } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, ...hStyle(0) },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, ...hStyle(1) },
      ...[1, 2].map((n) => ({ id: `TOC${n}`, name: `toc ${n}`, basedOn: "Normal", next: "Normal",
        run: { font: FONT, size: SZ }, paragraph: { spacing: { after: 0, line: LINE15 }, indent: { left: (n - 1) * 280 } } })),
    ],
  },
  numbering: {
    config: [
      { reference: "bul", levels: [
        { level: 0, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: IND + 360, hanging: 360 } } } }] },
      ...["num", "n1", "n5"].map((reference) => ({ reference, levels: [
        { level: 0, format: LevelFormat.DECIMAL, text: "%1)", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: IND + 360, hanging: 360 } } } }] })),
      { reference: "src", levels: [
        { level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 0, firstLine: IND } } } }] },
    ],
  },
  sections: [{
    properties: { page: PAGE, titlePage: true },
    headers: { first: new Header({ children: [] }), default: new Header({ children: [] }) },
    footers: {
      first: new Footer({ children: [] }),
      default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
        children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: SZ })] })] }),
    },
    children: [...title, ...toc, ...intro, ...task1, ...task2, ...task3, ...task4, ...task5, ...outro],
  }],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log(OUT, buf.length); });
