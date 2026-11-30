# JS-плагины Femboygram

Плагин — один `.js`-файл. Он выполняется в `JavaScriptCore` внутри приложения и
может перехватывать исходящие и входящие сообщения. Плагины не имеют доступа к
сети, файлам, UI или аккаунту: это намеренно маленький и предсказуемый API.

## Установка

Настройки Femboygram → **JS-плагины**:

1. **Импортировать .js** — откроется `UIDocumentPicker`, выберите файл.
2. **Вставить из буфера** — скопируйте код и нажмите строку.
3. Плагин появится в списке с переключателем.
4. Нажмите на плагин, чтобы увидеть версию/автора и удалить его.

Лимит размера — 512 КБ. Файл хранится в
`Application Support/Femboygram/plugins/<uuid>.js`, индекс — в
`plugins.json` рядом.

## Формат

```javascript
// @name Neon replies
// @version 1.0
// @author you

function onOutgoingMessage(text, peerId) {
    return text + " ✨";
}

function onIncomingMessage(text, peerId, authorId) {
    // наблюдение; возвращаемое значение игнорируется
}
```

Метаданные читаются из первых 40 строк:

- `// @name ...` — имя (до 60 символов);
- `// @version ...` — версия (до 20 символов);
- `// @author ...` — автор (до 60 символов).

Если метаданных нет, именем станет имя файла или `clipboard`.

## Хуки

### `onOutgoingMessage(text, peerId)`

Вызывается перед отправкой текста. Должен вернуть строку — новый текст. Если
функция отсутствует, вернула `undefined`/`null` или не строку, текст остаётся
без изменений.

```javascript
function onOutgoingMessage(text, peerId) {
    if (text.toLowerCase().includes("привет")) {
        return text + " 👋";
    }
    return text;
}
```

`peerId` — числовой id чата в виде строки (может быть большим, не приводите его
к `Number` без необходимости).

### `onIncomingMessage(text, peerId, authorId)`

Вызывается, когда в чат приходит новое сообщение. Возвращаемое значение
игнорируется. `authorId` — id автора или пустая строка, если автор неизвестен.

```javascript
function onIncomingMessage(text, peerId, authorId) {
    // Например, можно вести собственную статистику в глобальной переменной.
    // Отправить сообщение или изменить UI отсюда нельзя.
}
```

## Порядок и совместимость

1. Сначала выполняются хуки базового AyuGram (`AyuGramPluginHooks.beforeSend`).
2. Если базовый хук вернул `.cancel`, сообщение не отправляется, а хуки
   Femboygram не вызываются.
3. Если базовый хук заменил текст, Femboygram получает уже заменённый текст.
4. Плагины Femboygram выполняются в порядке установки; каждый следующий
   получает результат предыдущего.

Ошибка в одном плагине не ломает остальные: исключение сбрасывается, плагин
пропускается.

## Ограничения

- Нет `fetch`, `XMLHttpRequest`, файловых API и доступа к Telegram API.
- Нет `console.log`: используйте обычные JS-выражения и проверяйте плагин
  локально в Node.js/браузере.
- Нельзя отправить сообщение из `onIncomingMessage` — только наблюдать.
- Нельзя менять UI, настройки или баланс.
- Плагины выполняются на главном потоке при отправке; долгие циклы подвесят
  ввод. Держите код быстрым.
- `peerId` и `authorId` передаются строками, потому что 64-битные id не
  помещаются в точный `Number`.

## Примеры

### Добавить подпись только в один чат

```javascript
// @name Work signature
// @version 1.0
// @author you

const WORK_PEER = "123456789";

function onOutgoingMessage(text, peerId) {
    if (peerId === WORK_PEER && !text.endsWith("[work]")) {
        return text + " [work]";
    }
    return text;
}
```

### Фильтр стоп-слов

```javascript
// @name Clean replies
// @version 1.0
// @author you

const BLOCKED = ["badword1", "badword2"];

function onOutgoingMessage(text) {
    let result = text;
    for (const word of BLOCKED) {
        result = result.split(word).join("***");
    }
    return result;
}
```

### Счётчик входящих

```javascript
// @name Incoming counter
// @version 1.0
// @author you

var incomingCount = 0;

function onIncomingMessage(text, peerId, authorId) {
    incomingCount += 1;
}
```

## Безопасность

Плагин — это код, который выполняется с правами приложения. Устанавливайте
только те плагины, которым доверяете. Не запускайте обфусцированный код и не
вставляйте чужие плагины из непроверенных каналов. API намеренно не даёт
плагинам сеть и аккаунт, но JS-движок не является полноценной песочницей.
