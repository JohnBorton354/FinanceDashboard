import { X } from 'lucide-react';
import { ReactNode, useCallback, useEffect, useRef, useState } from 'react';

interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  size?: 'sm' | 'md' | 'lg' | 'xl';
  confirmOnClose?: boolean;
}

export function Modal({ isOpen, onClose, title, children, size = 'md', confirmOnClose = true }: ModalProps) {
  const formRef = useRef<HTMLDivElement>(null);
  const [hasChanges, setHasChanges] = useState(false);
  const initialValuesRef = useRef<Map<string, string>>(new Map());

  const captureInitialValues = useCallback(() => {
    if (!formRef.current) return;
    const inputs = formRef.current.querySelectorAll('input, textarea, select');
    const values = new Map<string, string>();
    inputs.forEach((input, index) => {
      const el = input as HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
      const key = el.name || `input-${index}`;
      if (el.type === 'checkbox') {
        values.set(key, (el as HTMLInputElement).checked ? 'checked' : '');
      } else {
        values.set(key, el.value);
      }
    });
    initialValuesRef.current = values;
    setHasChanges(false);
  }, []);

  const checkForChanges = useCallback(() => {
    if (!formRef.current) return false;
    const inputs = formRef.current.querySelectorAll('input, textarea, select');
    let changed = false;
    inputs.forEach((input, index) => {
      const el = input as HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
      const key = el.name || `input-${index}`;
      const initialValue = initialValuesRef.current.get(key) || '';
      let currentValue: string;
      if (el.type === 'checkbox') {
        currentValue = (el as HTMLInputElement).checked ? 'checked' : '';
      } else {
        currentValue = el.value;
      }
      if (currentValue !== initialValue) {
        changed = true;
      }
    });
    return changed;
  }, []);

  useEffect(() => {
    if (isOpen) {
      const timer = setTimeout(captureInitialValues, 100);
      return () => clearTimeout(timer);
    } else {
      initialValuesRef.current = new Map();
      setHasChanges(false);
    }
  }, [isOpen, captureInitialValues]);

  useEffect(() => {
    if (!isOpen || !formRef.current) return;

    const handleInput = () => {
      setHasChanges(checkForChanges());
    };

    const container = formRef.current;
    container.addEventListener('input', handleInput);
    container.addEventListener('change', handleInput);

    return () => {
      container.removeEventListener('input', handleInput);
      container.removeEventListener('change', handleInput);
    };
  }, [isOpen, checkForChanges]);

  const handleClose = useCallback(() => {
    if (confirmOnClose && hasChanges) {
      if (window.confirm('You have unsaved changes. Are you sure you want to close?')) {
        onClose();
      }
    } else {
      onClose();
    }
  }, [confirmOnClose, hasChanges, onClose]);

  const handleBackdropClick = useCallback((e: React.MouseEvent) => {
    if (e.target === e.currentTarget) {
      handleClose();
    }
  }, [handleClose]);

  useEffect(() => {
    if (!isOpen) return;

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        handleClose();
      }
    };

    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [isOpen, handleClose]);

  if (!isOpen) return null;

  const sizeClasses = {
    sm: 'max-w-sm',
    md: 'max-w-md',
    lg: 'max-w-2xl',
    xl: 'max-w-4xl',
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center"
      onClick={handleBackdropClick}
    >
      <div className="absolute inset-0 bg-black/60" />
      <div
        ref={formRef}
        className={`relative bg-gray-800 rounded-lg shadow-xl ${sizeClasses[size]} w-full mx-4 max-h-[90vh] overflow-auto`}
      >
        <div className="flex items-center justify-between p-4 border-b border-gray-700 sticky top-0 bg-gray-800 z-10">
          <h2 className="text-lg font-semibold">{title}</h2>
          <div className="flex items-center gap-2">
            {hasChanges && (
              <span className="text-xs text-yellow-500">Unsaved changes</span>
            )}
            <button onClick={handleClose} className="p-1 hover:bg-gray-700 rounded">
              <X size={20} />
            </button>
          </div>
        </div>
        <div className="p-4">{children}</div>
      </div>
    </div>
  );
}
