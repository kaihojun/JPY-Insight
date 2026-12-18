(() => {
    'use strict';

    const shell = document.querySelector('.auth-shell');
    if (!shell) return;

    // Enhance the original Django password inputs without replacing their values or names.
    for (const input of shell.querySelectorAll('input[type="password"]')) {
        const wrapper = document.createElement('div');
        wrapper.className = 'auth-password-wrap';

        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'auth-password-toggle';
        button.textContent = '보기';
        button.setAttribute('aria-controls', input.id);

        const label = input.labels?.[0]?.textContent.replace(/\s*\*\s*$/, '').trim() || '비밀번호';
        button.setAttribute('aria-label', label + ' 보기');

        input.before(wrapper);
        wrapper.append(input, button);

        button.addEventListener('click', () => {
            const reveal = input.type === 'password';
            input.type = reveal ? 'text' : 'password';
            button.textContent = reveal ? '숨기기' : '보기';
            button.setAttribute('aria-label', label + (reveal ? ' 숨기기' : ' 보기'));
        });
    }

    const signup = shell.querySelector('[data-auth-signup]');
    if (!signup) return;

    const password = signup.querySelector('[name="password1"]');
    const confirmation = signup.querySelector('[name="password2"]');
    if (!password || !confirmation) return;

    const status = document.createElement('p');
    status.id = 'auth-password-match';
    status.className = 'small mt-2 mb-0';
    status.setAttribute('aria-live', 'polite');
    confirmation.closest('.auth-field').append(status);

    const describedBy = confirmation.getAttribute('aria-describedby');
    confirmation.setAttribute('aria-describedby',
        [describedBy, status.id].filter(Boolean).join(' '));

    function updateMatch() {
        if (!confirmation.value) {
            status.textContent = '';
            status.classList.remove('text-success', 'text-danger');
            return;
        }
        const matched = password.value === confirmation.value;
        status.textContent = matched ? '비밀번호가 일치합니다.' : '비밀번호가 일치하지 않습니다.';
        status.classList.toggle('text-success', matched);
        status.classList.toggle('text-danger', !matched);
    }

    password.addEventListener('input', updateMatch);
    confirmation.addEventListener('input', updateMatch);
    updateMatch();
})();
