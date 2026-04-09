document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('check-form');
    const checkBtn = document.getElementById('check-btn');
    const btnText = document.querySelector('.btn-text');
    const spinner = document.getElementById('loading-spinner');
    const formError = document.getElementById('form-error');
    
    // Result elements
    const resultContainer = document.getElementById('result-container');
    const statusIndicator = document.getElementById('status-indicator');
    const resultStatus = document.getElementById('result-status');
    const lastChecked = document.getElementById('last-checked');
    const resultMessage = document.getElementById('result-message');
    const diffContainer = document.getElementById('diff-container');
    const diffContent = document.getElementById('diff-content');
    
    // History & Modal
    const historyBody = document.getElementById('history-body');
    const modal = document.getElementById('alert-modal');
    const closeModal = document.getElementById('close-modal');

    closeModal.addEventListener('click', () => modal.classList.add('hidden'));

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const urlInput = document.getElementById('url').value;
        const emailInput = document.getElementById('email').value;

        // Reset UI State
        checkBtn.disabled = true;
        btnText.textContent = 'Checking...';
        spinner.classList.remove('hidden');
        resultContainer.classList.add('hidden');
        diffContainer.classList.add('hidden');
        formError.classList.add('hidden');
        historyBody.innerHTML = '';

        try {
            const response = await fetch('/api/check', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: urlInput, email: emailInput })
            });

            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'General Server Error');
            }

            // Status Indicator logic
            if (data.status === 'Changed') {
                statusIndicator.textContent = '🔴';
                resultStatus.style.color = '#ef4444';
                // Trigger visual UI popup as requested
                modal.classList.remove('hidden');
            } else {
                statusIndicator.textContent = '🟢';
                resultStatus.style.color = '#10b981';
            }

            resultStatus.textContent = data.status;
            lastChecked.textContent = `Checked: ${data.last_checked}`;
            resultMessage.textContent = data.message;
            
            // Diffs
            if (data.diff && data.diff.length > 0) {
                diffContainer.classList.remove('hidden');
                diffContent.innerHTML = data.diff.map(line => {
                    if (line.startsWith('+')) return `<span style="color: #10b981;">${line}</span>`;
                    if (line.startsWith('-')) return `<span style="color: #ef4444;">${line}</span>`;
                    return line;
                }).join('\n');
            }

            // History Table
            if (data.history && data.history.length > 0) {
                const fragment = document.createDocumentFragment();
                data.history.forEach(item => {
                    const row = document.createElement('tr');
                    const color = item.status === 'Changed' ? '#ef4444' : '#10b981';
                    row.innerHTML = `
                        <td>${item.time}</td>
                        <td style="color:${item.status === 'Baseline Saved' ? '#3b82f6' : color}; font-weight:600;">
                            ${item.status}
                        </td>
                    `;
                    fragment.appendChild(row);
                });
                historyBody.appendChild(fragment);
            }

            resultContainer.classList.remove('hidden');
            
        } catch (error) {
            formError.textContent = error.message;
            formError.classList.remove('hidden');
        } finally {
            checkBtn.disabled = false;
            btnText.textContent = 'Check Now';
            spinner.classList.add('hidden');
        }
    });
});
