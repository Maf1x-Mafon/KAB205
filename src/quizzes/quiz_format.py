"""Read and write the teacher's plain-text quiz format. No HTML or code execution."""
import base64
import binascii
from io import BytesIO, StringIO
import re
import unicodedata


MAX_BYTES = 3 * 1024 * 1024
MAX_TEXT_BYTES = 512 * 1024
MAX_IMAGE_BYTES = 400 * 1024
MAX_IMAGE_SIDE = 2048
MAX_TEXT_ANSWERS = 8
MAX_ANSWER_LENGTH = 300
MAX_QUESTIONS = 60
MAX_OPTIONS = 6
IMAGE_TYPES = {'data:image/jpeg;base64': 'JPEG', 'data:image/png;base64': 'PNG',
               'data:image/webp;base64': 'WEBP'}


class Invalid(ValueError):
    """A validation message suitable for displaying to the quiz author."""


def normalize_answer(s):
    """Apply the same matching rules to accepted variants and student answers."""
    return ' '.join(unicodedata.normalize('NFC', s).casefold().replace('ё', 'е').split())


def _image(value, label):
    from PIL import Image
    if not isinstance(value, str):
        raise Invalid(f'{label} — выберите изображение JPEG, PNG или WebP.')
    header, sep, encoded = value.partition(',')
    if not sep or header not in IMAGE_TYPES or not encoded:
        raise Invalid(f'{label} — вставьте изображение JPEG, PNG или WebP в формате data URL.')
    if len(encoded) > 4 * ((MAX_IMAGE_BYTES + 2) // 3):
        raise Invalid(f'{label} — изображение должно занимать не более 400 КиБ.')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise Invalid(f'{label} — повреждена кодировка изображения.') from exc
    if len(raw) > MAX_IMAGE_BYTES:
        raise Invalid(f'{label} — изображение должно занимать не более 400 КиБ.')
    if base64.b64encode(raw).decode('ascii') != encoded:
        raise Invalid(f'{label} — повреждена кодировка изображения.')
    try:
        # Do not probe unrelated plugins, and check dimensions before decoding pixels.
        formats = (IMAGE_TYPES[header],)
        with Image.open(BytesIO(raw), formats=formats) as pic:
            if pic.format != formats[0]:
                raise Invalid(f'{label} — формат изображения не совпадает с указанным.')
            if min(pic.size) < 1 or max(pic.size) > MAX_IMAGE_SIDE:
                raise Invalid(f'{label} — размер изображения не должен превышать 2048 × 2048.')
            if getattr(pic, 'is_animated', False) or getattr(pic, 'n_frames', 1) != 1:
                raise Invalid(f'{label} — используйте изображение без анимации.')
            pic.verify()
        # verify() alone does not decompress JPEG or validate its entire pixel stream.
        with Image.open(BytesIO(raw), formats=formats) as pic:
            pic.load()
    except Invalid:
        raise
    except Exception as exc:
        # Pillow plugins raise different errors for malformed or truncated input.
        raise Invalid(f'{label} — не удалось прочитать изображение. Проверьте формат и файл.') from exc
    return value


def _field(value, label, limit, *, required=True):
    if not isinstance(value, str):
        raise Invalid(f'{label} — введите текст.')
    if len(value) > MAX_TEXT_BYTES:
        raise Invalid(f'{label} — не более {limit} символов.')
    # A field always occupies exactly one line of the exported TXT.
    value = unicodedata.normalize('NFC', value.replace('\r\n', '\n'))
    value = re.sub(r'[\r\n\t\u2028\u2029]', ' ', value)
    if any(c == '\ufffd' or (unicodedata.category(c) in ('Cc', 'Cs', 'Cf')
                             and c not in ('\u200c', '\u200d')) for c in value):
        raise Invalid(f'{label} — удалите служебные символы или проверьте кодировку файла.')
    value = value.strip()
    if required and not value.strip('\u200c\u200d '):
        raise Invalid(f'{label} — заполните поле.')
    if len(value) > limit:
        raise Invalid(f'{label} — не более {limit} символов.')
    return value


def _unique(values, label, *, answers=False):
    seen = {}
    for pos, value in enumerate(values, 1):
        key = normalize_answer(value) if answers else ' '.join(value.casefold().split())
        # Python identifiers such as next_Order and next_order differ in case.
        if not answers and '_' in value and value.isascii() and value.isidentifier():
            key = value
        if key in seen:
            raise Invalid(f'{label} {pos} повторяет № {seen[key]}. Измените текст.')
        seen[key] = pos


def _serialize(quiz, *, images=True):
    rows = ['Название: ' + quiz['title'], f"Время: {quiz['minutes']}"]
    for q in quiz['questions']:
        rows.extend(('', '? ' + q['text']))
        if images and 'image' in q:
            rows.append('@ ' + q['image'])
        if q.get('kind') == 'text':
            rows.extend('= ' + value for value in q['correct'])
        else:
            correct = q['correct'] if q.get('kind') == 'multi' else [q['correct']]
            rows.extend(('+ ' if i in correct else '- ') + text
                        for i, text in enumerate(q['options']))
        if q['why']:
            rows.append('! ' + q['why'])
    return '\n'.join(rows) + '\n'


def validate(quiz):
    """Return only canonical quiz fields, never database IDs, owners or revisions."""
    if not isinstance(quiz, dict):
        raise Invalid('Передайте название, время и вопросы квиза.')
    title = _field(quiz.get('title'), 'Название квиза', 160)
    minutes = quiz.get('minutes')
    if type(minutes) is not int or not 1 <= minutes <= 180:
        raise Invalid('Укажите целое число минут от 1 до 180.')
    items = quiz.get('questions')
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_QUESTIONS:
        raise Invalid(f'В квизе должно быть от 1 до {MAX_QUESTIONS} вопросов.')
    questions = []
    image_bytes = 0
    for number, q in enumerate(items, 1):
        label = f'Вопрос {number}'
        if not isinstance(q, dict):
            raise Invalid(f'{label} — неверный формат вопроса.')
        text = _field(q.get('text'), label, 900)
        options = q.get('options')
        correct = q.get('correct')
        kind = q.get('kind', 'single')
        if kind not in ('single', 'multi', 'text'):
            raise Invalid(f'{label} — выберите тип вопроса.')
        if kind == 'text':
            if options != []:
                raise Invalid(f'{label} — для ответа текстом оставьте список вариантов пустым.')
            if not isinstance(correct, list) or not 1 <= len(correct) <= MAX_TEXT_ANSWERS:
                raise Invalid(f'{label} — укажите от 1 до {MAX_TEXT_ANSWERS} ответов со знаком «=».')
            choices = []
            correct = [_field(answer, f'{label}, ответ {i}', MAX_ANSWER_LENGTH)
                       for i, answer in enumerate(correct, 1)]
            _unique(correct, f'{label}, ответ', answers=True)
        else:
            if not isinstance(options, list) or not 2 <= len(options) <= MAX_OPTIONS:
                raise Invalid(f'{label} — нужно от 2 до {MAX_OPTIONS} вариантов ответа.')
            choices = [_field(opt, f'{label}, вариант {i}', 400)
                       for i, opt in enumerate(options, 1)]
            _unique(choices, f'{label}, вариант')
            if kind == 'multi':
                if (not isinstance(correct, list) or not 2 <= len(correct) <= len(choices)
                        or any(type(i) is not int or not 0 <= i < len(choices) for i in correct)
                        or len(set(correct)) != len(correct)):
                    raise Invalid(f'{label} — отметьте минимум два разных варианта знаком «+».')
                correct = sorted(correct)
            elif type(correct) is not int or not 0 <= correct < len(choices):
                raise Invalid(f'{label} — отметьте один правильный ответ знаком «+».')
        why = _field(q.get('why', ''), f'{label}, пояснение', 900, required=False)
        item = dict(text=text, options=choices, correct=correct, why=why)
        if kind != 'single':
            item['kind'] = kind
        if 'image' in q:
            if isinstance(q['image'], str):
                image_bytes += len(q['image']) + 3  # ASCII data URL plus "@ " and newline
                if image_bytes > MAX_BYTES:
                    raise Invalid('Сценарий с изображениями должен занимать не более 3 МиБ.')
            item['image'] = _image(q['image'], label)
        questions.append(item)
    _unique((q['text'] for q in questions), 'Вопрос')
    cleaned = dict(title=title, minutes=minutes, questions=questions)
    text_bytes = len(_serialize(cleaned, images=False).encode('utf-8'))
    if text_bytes > MAX_TEXT_BYTES:
        raise Invalid('Сократите текст квиза до 512 КиБ в кодировке UTF-8.')
    if text_bytes + image_bytes > MAX_BYTES:
        raise Invalid('Сценарий с изображениями должен занимать не более 3 МиБ.')
    return cleaned


def parse(text):
    """Parse decoded TXT with optional UTF-8 BOM, CRLF, and blank lines."""
    if not isinstance(text, str):
        raise Invalid('Выберите TXT-файл или вставьте текст сценария.')
    if len(text) > MAX_BYTES or len(text.encode('utf-8', 'surrogatepass')) > MAX_BYTES:
        raise Invalid('Размер сценария не должен превышать 3 МиБ.')
    questions = []
    quiz = {'questions': questions}
    text_bytes = 0
    q = None
    for number, raw in enumerate(StringIO(text, newline=''), 1):
        line = raw.removeprefix('\ufeff') if number == 1 else raw
        line = line.strip(' \t\u00a0\r\n')
        if not line.startswith('@'):
            text_bytes += len(raw.encode('utf-8', 'surrogatepass'))
            if text_bytes > MAX_TEXT_BYTES:
                raise Invalid('Сократите текст квиза до 512 КиБ в кодировке UTF-8.')
        if not line:
            continue
        prefix = f'Строка {number}'
        marker, value = line[0], line[1:].strip(' \t\u00a0')
        if marker == '?':
            if 'title' not in quiz or 'minutes' not in quiz:
                raise Invalid(f'{prefix} — перед вопросами укажите «Название: …» и «Время: 15».')
            if len(questions) >= MAX_QUESTIONS:
                raise Invalid(f'{prefix} — допускается не более {MAX_QUESTIONS} вопросов.')
            q = {'text': value, 'options': []}
            questions.append(q)
        elif marker in '+-!=@':
            if q is None:
                raise Invalid(f'{prefix} — сначала добавьте вопрос со знаком «?».')
            if 'why' in q:
                raise Invalid(f'{prefix} — после пояснения начните новый вопрос со знака «?».')
            if marker == '@':
                if 'image' in q:
                    raise Invalid(f'{prefix} — у вопроса может быть только одно изображение.')
                q['image'] = value
            elif marker == '!':
                if not value:
                    raise Invalid(f'{prefix} — укажите пояснение или уберите знак «!».')
                q['why'] = value
            elif marker == '=':
                if q['options']:
                    raise Invalid(f'{prefix} — нельзя смешивать «=» и варианты «+» или «-».')
                q['kind'] = 'text'
                answers = q.setdefault('correct', [])
                if len(answers) >= MAX_TEXT_ANSWERS:
                    raise Invalid(f'{prefix} — у вопроса не более {MAX_TEXT_ANSWERS} ответов.')
                answers.append(value)
            else:
                if q.get('kind') == 'text':
                    raise Invalid(f'{prefix} — нельзя смешивать «=» и варианты «+» или «-».')
                if len(q['options']) >= MAX_OPTIONS:
                    raise Invalid(f'{prefix} — у вопроса не более {MAX_OPTIONS} вариантов ответа.')
                if marker == '+':
                    if 'correct' not in q:
                        q['correct'] = len(q['options'])
                    else:
                        if 'kind' not in q:
                            q['kind'] = 'multi'
                            q['correct'] = [q['correct']]
                        q['correct'].append(len(q['options']))
                q['options'].append(value)
        elif q is None:
            label, sep, value = line.partition(':')
            key = {'название': 'title', 'время': 'minutes'}.get(label.strip().casefold())
            if not sep or not key:
                raise Invalid(f'{prefix} — ожидается «Название: …», «Время: 15» или вопрос со знаком «?».')
            if key in quiz:
                raise Invalid(f'{prefix} — этот заголовок уже указан.')
            if key == 'minutes':
                if not re.fullmatch(r'[0-9]{1,3}', value.strip(' \t\u00a0')):
                    raise Invalid(f'{prefix} — укажите время целым числом минут от 1 до 180.')
                quiz[key] = int(value)
            else:
                quiz[key] = value
        else:
            raise Invalid(f'{prefix} — используйте «?» для вопроса, «@» для картинки, «+», «-» или «=» для ответа и «!» для пояснения.')
    if not questions:
        raise Invalid('Добавьте хотя бы один вопрос. Начните строку вопроса со знака «?».')
    return validate(quiz)


def dump(quiz):
    """Return a canonical Unicode TXT document with a terminal newline."""
    return _serialize(validate(quiz))
