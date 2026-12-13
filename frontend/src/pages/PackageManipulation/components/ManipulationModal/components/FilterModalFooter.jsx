import Button from '@components/Button';

import './FilterModalFooter.css';

function FilterModalFooter({ onClick, }) {
    return (
        <footer className="manipulation-modal__footer">
            <Button
                buttonText='Cerrar'
                type='button'
                onClick={onClick}
                icon={false}
                background_color='surface'
            />
        </footer>
    );
}

export default FilterModalFooter;
