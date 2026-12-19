import './VirtualKeyboard.css';

export default function KeyboardField({ label, value, placeholder, masked, active, onActivate }) {
  return (
    <button
      type="button"
      className={`kf${active ? ' kf--active' : ''}`}
      onClick={onActivate}
    >
      {label && <span className="kf__label">{label}</span>}
      <span className="kf__value">
        {value ? (
          masked ? '•'.repeat(value.length) : value
        ) : (
          <span className="kf__placeholder">{placeholder}</span>
        )}
      </span>
    </button>
  );
}