import { useEffect, useRef, useState } from 'react';
import './VirtualKeyboard.css';

const LETTER_ROWS = [
  'qwertyuiop'.split(''),
  'asdfghjkl'.split(''),
  ['shift', ...'zxcvbnm'.split(''), 'backspace'],
];

const SYMBOL_ROWS = [
  '1234567890'.split(''),
  ['-', '_', '/', ':', '?', '=', '&', '%', '#', '@'],
  ['(', ')', '.', ',', '!', '+', '~', 'backspace'],
];

const BOTTOM_ROWS = {
  text: [null, ',', 'space', '.', 'ok'],
  url: [null, ':', '/', '.', '.com', 'ok'],
};

const NUMERIC_ROWS = [
  ['1', '2', '3'],
  ['4', '5', '6'],
  ['7', '8', '9'],
  ['backspace', '0', 'ok'],
];

const LABEL = {
  shift: '⇧',
  backspace: '⌫',
  symbols: '?123',
  letters: 'abc',
  space: 'spațiu',
  ok: 'OK',
};
const NUMERIC_LABEL = { backspace: 'Șterge', ok: 'OK' };
const ARIA = { shift: 'Majuscule', backspace: 'Șterge', symbols: 'Simboluri', letters: 'Litere' };
const WIDTH = { shift: 1.5, backspace: 1.5, symbols: 1.5, letters: 1.5, space: 5, ok: 2, '.com': 1.5 };

const REPEAT_DELAY_MS = 400;
const REPEAT_INTERVAL_MS = 70;

export default function VirtualKeyboard({
  value,
  onChange,
  onSubmit,
  layout = 'text',
  maxLength,
  mask = false,
  showPreview = true,
  docked = layout !== 'numeric',
}) {
  const [page, setPage] = useState('letters');
  const [shift, setShift] = useState(false);

  const valueRef = useRef(value);
  useEffect(() => {
    valueRef.current = value;
  }, [value]);

  const timers = useRef({ timeout: null, interval: null });
  useEffect(() => {
    const t = timers.current;
    return () => {
      clearTimeout(t.timeout);
      clearInterval(t.interval);
    };
  }, []);

  const commit = (next) => {
    valueRef.current = next;
    onChange(next);
  };

  const insert = (text) => {
    const current = valueRef.current;
    if (maxLength != null && current.length + text.length > maxLength) return;
    commit(current + text);
  };

  const deleteLast = () => {
    const current = valueRef.current;
    if (current) commit(current.slice(0, -1));
  };

  const startDelete = () => {
    deleteLast();
    timers.current.timeout = setTimeout(() => {
      timers.current.interval = setInterval(deleteLast, REPEAT_INTERVAL_MS);
    }, REPEAT_DELAY_MS);
  };
  const stopDelete = () => {
    clearTimeout(timers.current.timeout);
    clearInterval(timers.current.interval);
  };

  const press = (key) => {
    switch (key) {
      case 'shift':
        setShift((s) => !s);
        return;
      case 'symbols':
        setPage('symbols');
        return;
      case 'letters':
        setPage('letters');
        return;
      case 'space':
        insert(' ');
        return;
      case 'ok':
        onSubmit?.();
        return;
      default: {
        const isLetter = key.length === 1 && key >= 'a' && key <= 'z';
        insert(isLetter && shift ? key.toUpperCase() : key);
        if (isLetter && shift) setShift(false);
      }
    }
  };

  let rows;
  if (layout === 'numeric') {
    rows = NUMERIC_ROWS;
  } else {
    const [, ...bottom] = BOTTOM_ROWS[layout] ?? BOTTOM_ROWS.text;
    rows = [
      ...(page === 'letters' ? LETTER_ROWS : SYMBOL_ROWS),
      [page === 'letters' ? 'symbols' : 'letters', ...bottom],
    ];
  }

  const renderKey = (key) => {
    const isLetter = key.length === 1 && key >= 'a' && key <= 'z';
    const label =
      layout === 'numeric'
        ? (NUMERIC_LABEL[key] ?? key)
        : (LABEL[key] ?? (shift && isLetter ? key.toUpperCase() : key));

    const classes = ['vk__key'];
    if (key in LABEL) classes.push('vk__key--special');
    if (key === 'ok') classes.push('vk__key--ok');
    if (key === 'shift' && shift) classes.push('vk__key--on');

    const common = {
      key,
      type: 'button',
      className: classes.join(' '),
      style: { flex: `${WIDTH[key] ?? 1} 1 0` },
      'aria-label': ARIA[key],
    };

    if (key === 'backspace') {
      return (
        <button
          {...common}
          onPointerDown={startDelete}
          onPointerUp={stopDelete}
          onPointerLeave={stopDelete}
          onPointerCancel={stopDelete}
        >
          {label}
        </button>
      );
    }

    return (
      <button {...common} onClick={() => press(key)}>
        {label}
      </button>
    );
  };

  return (
    <div
      className={`vk vk--${layout}${docked ? ' vk--docked' : ''}`}
      role="group"
      aria-label="Tastatură virtuală"
      onContextMenu={(e) => e.preventDefault()}
    >
      {showPreview && (
        <div className="vk__preview" aria-live="polite">
          <span className="vk__preview-text">{mask ? '•'.repeat(value.length) : value}</span>
          <span className="vk__caret" aria-hidden="true" />
        </div>
      )}
      {rows.map((row, i) => (
        <div className="vk__row" key={i}>
          {row.map(renderKey)}
        </div>
      ))}
    </div>
  );
}