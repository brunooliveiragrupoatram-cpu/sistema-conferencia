st.components.v1.html(
        """
        <script>
            function configurarInputColetor() {
                var doc = window.parent.document;
                var input = doc.querySelector('input[placeholder="PASSE O LEITOR AQUI..."]');
                if (input && doc.activeElement !== input) {
                    input.setAttribute('inputmode', 'none');
                    // Truque do readonly para o Android não levantar o teclado virtual ao focar
                    input.setAttribute('readonly', 'readonly');
                    input.focus();
                    setTimeout(function() {
                        input.removeAttribute('readonly');
                    }, 50);
                }
            }
            setInterval(configurarInputColetor, 400);
        </script>
        """,
        height=0,
    )