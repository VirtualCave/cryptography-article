# Del Q-Day al «AI-Day»: ¿hay que migrar ya a la criptografía postcuántica?

Un debate sobre el [post de @AnthropicAI del 3 de diciembre de 2026](https://x.com/AnthropicAI/status/2128328091781226844), con benchmarks reproducibles de criptografía postcuántica frente a la clásica y dos demostraciones en Qiskit: Shor y BB84.

**VirtualCave** · Fecha de corte: 7 de diciembre de 2026 · Código: [MIT](LICENSE) · Texto y figuras: [CC BY 4.0](LICENSE-CONTENIDO.md)

> [!NOTE]
> Historia en marcha: el NIST prepara un calendario de retirada más agresivo, y los descubrimientos que motivaron los avisos siguen sin publicarse. Las cifras salen de una sola máquina ([§ 8](#8-cómo-reproducir)).

## Resumen

- **Qué pasó.** Entre el 30 de noviembre y el 5 de diciembre de 2026 coincidieron unos artículos de Anthropic contra los retículos, un aviso del Gobierno de EE. UU. sobre descubrimientos criptográficos hechos con IA y una declaración de ocho tecnológicas que pide migrar cuanto antes a la criptografía postcuántica (PQC).
- **Qué no pasó.** Nadie ha publicado una rotura de RSA, de las curvas elípticas ni de los estándares del NIST, y los descubrimientos privados siguen en secreto.
- **Cuánto cuesta migrar.** En un MacBook Air M5, el intercambio de claves híbrido X25519MLKEM768 añade 77 µs de CPU por handshake y algo más de 1 kB en cada sentido. Con certificados ML-DSA, en cambio, el servidor envía 15 856 bytes criptográficos en lugar de 574.
- **Qué opinamos.** Hay que migrar ya el intercambio de claves, en modo híbrido, y planificar sin prisas las firmas. Y hay que exigir que se publique lo descubierto.
- **El repositorio** mide ML-KEM y ML-DSA frente a RSA, ECDH, ECDSA y Ed25519, modela TLS 1.3 y simula Shor y BB84 en Qiskit.

## Índice

1. [El post](#1-el-post)
2. [Cronología](#2-cronología)
3. [Lo mínimo que hay que saber](#3-lo-mínimo-que-hay-que-saber)
4. [El debate](#4-el-debate)
5. [El experimento](#5-el-experimento)
6. [Resultados](#6-resultados)
7. [Conclusión](#7-conclusión)
8. [Cómo reproducir](#8-cómo-reproducir)
9. [Referencias](#9-referencias)
10. [Licencias](#10-licencias)

## 1. El post

El 3 de diciembre de 2026 a las 03:18 UTC, la cuenta de Anthropic en X publicó una declaración conjunta de Amazon, Anthropic, Apple, Cloudflare, Google, Microsoft, OpenAI y Oracle. En dos frases, las firmantes apoyan la guía del Gobierno de EE. UU. que urge a adoptar los algoritmos postcuánticos del NIST y a acelerar la migración todo lo posible, y se ofrecen a ayudar a desplegarla. El 7 de diciembre sumaba unos 50,6 millones de visualizaciones.

No nombra algoritmos ni plazos, y no menciona la IA. Su peso está en quién firma: las empresas que controlan navegadores, sistemas operativos, nubes y CDN. Hasta la lista baila: el post nombra a ocho, igual que [Google](https://blog.google/innovation-and-ai/technology/safety-security/post-quantum-cryptography-statement/) y [Al Jazeera](https://www.aljazeera.com/economy/2026/12/3/tech-giants-urge-shift-to-post-quantum-encryption-after-us-govt-warning), pero las páginas de la declaración en [anthropic.com](https://www.anthropic.com/news/joint-statement-post-quantum-cryptography) y [openai.com](https://openai.com/index/joint-statement-post-quantum-cryptography/) añaden a Meta, sin ninguna nota.

La «guía del Gobierno» había llegado el día antes. Una [declaración de la ONCD, la NSA y la CISA](https://www.cisa.gov/news-events/news/joint-statement-recent-advances-cryptographic-and-cybersecurity-capabilities) afirma que los modelos frontera «SI» (de *superintelligence*) han resuelto problemas matemáticos abiertos, y que empresas estadounidenses han revelado descubrimientos que afectan a parte de la criptografía en uso. Aun así, no ven una amenaza inmediata y generalizada. La NSA publicó además un aviso que no hemos podido leer (nsa.gov responde con un error 403), así que lo citamos a través de la prensa.

El 5 de diciembre, [OpenAI y Anthropic](https://openai.com/index/joint-statement-recent-advances-cryptography/) completaron el cuadro. Cada una, por separado y probando modelos no publicados, encontró debilidades en las matemáticas de parte de la criptografía de Internet. Según ellas, esas debilidades siempre estuvieron ahí, no afectan a los estándares postcuánticos del NIST y no tienen relación con los artículos sobre retículos que Anthropic publicó el 30 de noviembre. No publican métodos ni plazos, y migrarán sus propios sistemas en el primer semestre de 2027.

La pregunta de fondo es si el mundo debe acelerar una migración enorme por unos hallazgos que no puede ver. De ahí el título: se hablaba del *Q-Day*, el día en que un ordenador cuántico rompa RSA, y Matthew Prince (Cloudflare) sugiere llamar «post-IA» a los nuevos estándares.

## 2. Cronología

| Fecha | Qué pasó |
|---|---|
| 22 jun 2026 | La [orden ejecutiva 14412](https://www.whitehouse.gov/presidential-actions/2026/06/securing-the-nation-against-advanced-cryptographic-attacks/) ordena migrar a PQC los sistemas federales de alto valor: el intercambio de claves antes del 31-12-2030 y las firmas antes del 31-12-2031. |
| 28 jul | Anthropic [publica dos ataques](https://www.anthropic.com/research/discovering-cryptographic-weaknesses) hallados con Claude Mythos Preview: contra HAWK, candidato a firma del NIST, y contra AES-128 reducido a 7 rondas. Ninguno tiene impacto práctico. |
| ago | El [RFC 10024](https://www.rfc-editor.org/info/rfc10024) estandariza los grupos híbridos de TLS 1.3, como X25519MLKEM768. |
| 27 oct | El [NIST IR 8547](https://csrc.nist.gov/pubs/ir/8547/final) declara obsoleta después de 2030 la clave pública vulnerable a Shor y la prohíbe después de 2035. |
| 30 nov | Anthropic publica [cuatro artículos sobre retículos](https://github.com/anthropics/formal-math/tree/main/lattices) formalizados en Lean 4. El [CIRG](https://cirg.org/statements/1/), un grupo de 21 criptógrafos, publica su primera evaluación. |
| 1 dic | Cloudflare [sostiene](https://blog.cloudflare.com/pq-is-still-safe/) que la PQC sigue siendo segura; el 73 % de su tráfico humano ya usa intercambio de claves postcuántico. |
| 2 dic | [Declaración de ONCD, NSA y CISA](https://www.cisa.gov/news-events/news/joint-statement-recent-advances-cryptographic-and-cybersecurity-capabilities) y aviso de la NSA. El [NCSC británico](https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography) pide acción urgente sin cambiar sus plazos. La declaración de la industria lleva esta fecha en las webs. |
| **3 dic, 03:18 UTC** | **[El post de @AnthropicAI](https://x.com/AnthropicAI/status/2128328091781226844).** |
| 3 dic | El [NIST](https://www.nist.gov/pqc/nist-statement-implications-recent-research-cryptographic-security) promete un calendario de retirada más agresivo, sin fechas. [Chrome](https://blog.google/security/keeping-https-connections-safe-in-chrome/) dejará de confiar en las claves ECDSA P-256 de las autoridades de certificación. [Let's Encrypt](https://letsencrypt.org/2026/12/03/crypto-algorithms) prevé certificados Merkle (MTC) con ML-DSA a principios de febrero de 2027. [Cloudflare](https://blog.cloudflare.com/project-quantum-leap/) adelanta de 2029 a 2027 su objetivo de ser totalmente postcuántica. [Mozilla](https://blog.mozilla.org/en/mozilla/post-quantum-transition/) acelera su transición. |
| 4 dic | El [aviso de Chrome en CCADB](https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ) fija la fecha: desde el 15-3-2027, Chrome 164 y posteriores rechazarán las cadenas con claves de CA P-256. [Edge](https://blogs.windows.com/msedgedev/2026/12/04/post-quantum-certificate-changes-coming-to-microsoft-edge/) hará lo mismo. [Singapur](https://www.csa.gov.sg/alerts-and-advisories/advisories/ad-2026-020/) mantiene sus plazos. Shafi Goldwasser publica una [tribuna en Fortune](https://fortune.com/2026/12/04/ai-quantum-computing-cryptography-goldwasser-anthropic-lattice/). |
| 5 dic | [Declaración conjunta de OpenAI y Anthropic](https://openai.com/index/joint-statement-recent-advances-cryptography/) sobre sus descubrimientos. |

## 3. Lo mínimo que hay que saber

### 3.1 La amenaza cuántica

El [algoritmo de Shor](https://arxiv.org/abs/quant-ph/9508027) factoriza y calcula logaritmos discretos en tiempo polinómico, así que rompe RSA, Diffie-Hellman, ECDH, ECDSA y Ed25519: toda la clave pública desplegada. El [de Grover](https://arxiv.org/abs/quant-ph/9605043) solo acelera de forma cuadrática la fuerza bruta contra el cifrado simétrico, y se paraleliza mal. El NIST sigue considerando suficiente AES-128, y AES-256 es un seguro barato ([§ 6.6](#66-simétrica-aes-256-frente-a-grover)).

El ordenador capaz de ejecutar Shor no existe, pero las estimaciones de recursos bajan año tras año. [Gidney (2025)](https://arxiv.org/abs/2505.15917) calcula que RSA-2048 caería en menos de una semana con menos de un millón de qubits ruidosos, y [Babbush et al. (2026)](https://eprint.iacr.org/2026/625), que la curva secp256k1 de Bitcoin caería en minutos con menos de medio millón de qubits físicos.

### 3.2 La PQC no es criptografía cuántica

La PQC es software clásico, basado en problemas para los que no se conoce ningún algoritmo cuántico eficiente. En agosto de 2024, el NIST publicó tres estándares:

- [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), ML-KEM (antes Kyber), para encapsular claves.
- [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), ML-DSA (antes Dilithium), para firmar. Este y ML-KEM se basan en retículos modulares.
- [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final), SLH-DSA, firmas basadas solo en funciones hash.

Faltan FN-DSA (Falcon), que irá en FIPS 206, y [HQC](https://www.nist.gov/news-events/news/2025/03/nist-selects-hqc-fifth-algorithm-post-quantum-encryption), un KEM basado en códigos correctores previsto para 2027 ([estado](https://csrc.nist.gov/projects/post-quantum-cryptography/post-quantum-cryptography-standardization)).

La distribución cuántica de claves (QKD), como [BB84](https://arxiv.org/abs/2003.06557), es otra cosa: usa la física para detectar escuchas y exige hardware dedicado y un canal clásico autenticado ([§ 6.8](#68-bb84-criptografía-cuántica-con-letra-pequeña)).

### 3.3 Guarda ahora, descifra después

El argumento más fuerte a favor de la prisa no necesita ningún ordenador cuántico. Quien grabe hoy tráfico cifrado con ECDH podrá descifrarlo el día que sepa romperlo, por vía cuántica o matemática. Este ataque, *harvest now, decrypt later*, hace retroactivo el riesgo para la confidencialidad. Las firmas, en cambio, solo hay que protegerlas mientras son válidas, salvo las raíces de confianza y el firmware de larga vida.

[Mosca](https://eprint.iacr.org/2015/1075) lo formuló como una desigualdad. Si los años que tus datos deben seguir siendo secretos (*x*) más los que tardarás en migrar (*y*) superan los que faltan para la rotura (*z*), llegas tarde. Esta semana no ha cambiado *x* ni *y*, sino la incertidumbre sobre *z*.

### 3.4 Híbridos

Un esquema híbrido combina un algoritmo clásico y uno postcuántico para que el atacante tenga que romper los dos. X25519MLKEM768 ([RFC 10024](https://www.rfc-editor.org/info/rfc10024)) concatena los secretos de ML-KEM-768 y X25519. Chrome lo usa por defecto desde la [versión 131](https://security.googleblog.com/2024/09/a-new-path-for-kyber-on-web.html), Firefox lo prefiere, iOS y macOS 26 lo [ofrecen por defecto](https://support.apple.com/en-us/122756) y [OpenSSL 3.5](https://openssl-library.org/news/openssl-3.5-notes/) lo envía en su configuración de serie. [OpenSSH](https://www.openssh.org/releasenotes.html) usa su equivalente, `mlkem768x25519-sha256`, por defecto desde la versión 10.0.

## 4. El debate

### 4.1 «Hay que migrar ya»

**El riesgo es retroactivo.** Todo lo que se cifre hoy con ECDH o RSA queda expuesto a cualquier rotura futura. Si las debilidades estaban ahí desde siempre, importa menos cuándo se publiquen que quién más pueda encontrarlas.

**Las señales son excepcionales.** La NSA, el NIST, el NCSC británico, los navegadores y las autoridades de certificación se han movido a la vez. Chrome y Edge retirarán la confianza en las claves P-256 de las autoridades de certificación con poco más de tres meses de aviso. [Mozilla](https://blog.mozilla.org/en/mozilla/post-quantum-transition/) dice entender que ha habido un avance sustancial en el criptoanálisis *clásico* de al menos un criptosistema de clave pública muy desplegado, quizá ya al alcance de Estados con muchos recursos.

**Es barato.** En nuestras medidas ([§ 6.2](#62-intercambio-de-claves)), ML-KEM-768 encapsula y desencapsula más deprisa que X25519, y el híbrido añade 77 µs por handshake. Según [Cloudflare](https://blog.cloudflare.com/pq-is-still-safe/), ya lo usa el 73 % de sus conexiones humanas.

**Migrar lleva años.** La orden ejecutiva 14412 fija 2030 y 2031 para los sistemas federales de alto valor, y el NIST, 2030 para declarar obsoletos RSA y las curvas elípticas y 2035 para prohibirlos, con la promesa de adelantarlo. Daniele Micciancio advirtió en [Al Jazeera](https://www.aljazeera.com/economy/2026/12/1/anthropic-unveils-algorithm-that-could-theoretically-break-post-quantum-enc) que frenar la transición sería el mayor error, porque a un futuro ordenador cuántico le costará mucho menos romper RSA.

### 4.2 «Calma: no hay nada roto»

**Nadie ha publicado una rotura.** Rob Joyce, con más de tres décadas en la NSA, cree que se está leyendo demasiado en los avisos: «There is no break of RSA» ([Breaking Defense](https://breakingdefense.com/2026/12/nsa-urges-immediate-shift-to-post-quantum-encryption-for-national-security-systems/)). Para él, es una llamada estratégica a la acción, no una emergencia táctica. El propio Gobierno descarta una amenaza inmediata y generalizada, el [NCSC](https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography) pide a la mayoría un enfoque mesurado y [Singapur](https://www.csa.gov.sg/alerts-and-advisories/advisories/ad-2026-020/) mantiene sus plazos de 2031 y 2035.

**El ordenador cuántico no existe.** Nuestro Shor simulado necesita 61 s y 994 MiB de memoria para factorizar el 143, mientras que Pollard–Brent factoriza números de 80 bits en 140 ms en el mismo portátil ([§ 6.7](#67-shor-en-qiskit-la-amenaza-a-escala-de-juguete)).

**La prisa tiene riesgos.** Las firmas postcuánticas multiplican por 28 los bytes criptográficos del handshake ([§ 6.4](#64-tls-13-cuántos-bytes-añade)), y [Apple](https://support.apple.com/en-us/122756) avisa de que algunos servidores antiguos fallan con un `ClientHello` grande. [KyberSlash](https://eprint.iacr.org/2024/1049) encontró fugas por tiempo en varias implementaciones de Kyber, incluida la de referencia. Y los certificados MTC aún no se emiten en producción.

**Los incentivos importan.** Quien da la alarma vende la IA que la provoca, y un documento oficial que habla de «superinteligencia» es una publicidad formidable. Sin los métodos, nadie puede separar el hallazgo del relato.

### 4.3 La paradoja de los retículos

El principal de los [cuatro artículos](https://github.com/anthropics/formal-math/tree/main/lattices) del 30 de noviembre, hallados con modelos Claude no publicados, describe un algoritmo *cuántico* cuasipolinómico para Module-LWE, el problema en que se basan ML-KEM y ML-DSA, cuando crece el grado *n* del anillo. Esos estándares fijan *n* = 256 y escalan el rango, así que el resultado no se les aplica directamente. Según el [CIRG](https://cirg.org/statements/1/), ni 2<sup>1000</sup> operaciones cuánticas bastarían contra ML-KEM-512 o ML-DSA-44, y [Cloudflare](https://blog.cloudflare.com/pq-is-still-safe/) da un coste del mismo orden frente a un objetivo de seguridad de 2<sup>128</sup>. Chris Peikert habló en [Al Jazeera](https://www.aljazeera.com/economy/2026/12/1/anthropic-unveils-algorithm-that-could-theoretically-break-post-quantum-enc) de un ordenador del tamaño de una galaxia, aunque admitió que la incertidumbre ha crecido.

La paradoja es migrar a retículos estructurados justo cuando la IA les busca grietas, y los precedentes no tranquilizan. [SIKE](https://eprint.iacr.org/2022/975), candidato del NIST, cayó en unos diez minutos en un solo núcleo. [Rainbow](https://eprint.iacr.org/2022/214), finalista, en unas 53 horas en un portátil, con los parámetros de nivel 1 de la segunda ronda. Y en julio, Anthropic [redujo a la mitad](https://www.anthropic.com/research/discovering-cryptographic-weaknesses) el tamaño efectivo de las claves de HAWK. Los retículos llevan dos décadas resistiendo, pero no conviene apostarlo todo a un supuesto. Las respuestas coinciden con las del CIRG:

- **Híbridos.** Para romper X25519MLKEM768 hay que romper las curvas *y* los retículos.
- **Diversidad de supuestos**, con SLH-DSA (funciones hash) y HQC (códigos), aunque cuesta: SLH-DSA-SHA2-128f firma en 2,79 ms, frente a 188 µs de ML-DSA-44 ([§ 6.5](#65-python-frente-a-código-nativo)).
- **Agilidad** para cambiar de algoritmo sin rehacer el sistema.
- **El nivel de seguridad más alto posible.** Con ML-KEM-1024 y ML-DSA-87, el servidor envía 29 931 bytes, 52 veces más que hoy.

### 4.4 Transparencia frente a divulgación responsable

Lo normal es avisar, esperar al parche y publicar. Aquí el «parche» es migrar Internet entera, y pedirlo sin explicar el motivo impide priorizar. Callar tiene sentido si una debilidad clásica afecta a sistemas desplegados, pero hay razones para desconfiar. Según Al Jazeera, Damien Stehlé (PQShield) calificó de caótica la gestión de Anthropic y dijo que compartir los hallazgos en secreto con unos pocos garantizaba los rumores. Scott Aaronson cuestionó la comunicación previa a la publicación ([CIO](https://www.cio.com/article/4255098/anthropics-ai-driven-cryptography-breakthrough-puts-enterprise-crypto-agility-to-the-test-2.html)). Anne Neuberger, exasesora adjunta de Seguridad Nacional de EE. UU. para ciberseguridad, pidió un proceso formal de divulgación ([Defense One](https://www.defenseone.com/threats/2026/12/anthropic-research-raises-questions-about-security-post-quantum-encryption/417494/)), y el Comité de Seguridad Nacional de la Cámara de Representantes ha pedido a Anthropic y OpenAI una sesión informativa clasificada.

Los conflictos de interés también alcanzan a quienes opinan: Shafi Goldwasser, que en [Fortune](https://fortune.com/2026/12/04/ai-quantum-computing-cryptography-goldwasser-anthropic-lattice/) pide migrar y diversificar, cofundó una empresa de cifrado homomórfico. Eso no invalida sus argumentos, pero obliga a pedir pruebas. Ayudarían un calendario público de divulgación, revisores independientes y, como pide el CIRG, que los laboratorios publiquen también sus intentos fallidos.

### 4.5 Lo que sabemos y lo que no

| Lo que sabemos | Lo que no sabemos |
|---|---|
| Los artículos sobre retículos son teóricos y no amenazan ML-KEM ni ML-DSA con los parámetros estándar (CIRG, Cloudflare, Singapur). | Qué algoritmos afectan los descubrimientos privados de OpenAI y Anthropic. |
| Según sus autoras, esos descubrimientos no afectan a los estándares postcuánticos del NIST ni tienen relación con los artículos sobre retículos. | Si son un avance clásico, como entiende Mozilla, y contra qué: RSA, las curvas elípticas, ambos u otra cosa. |
| EE. UU., Reino Unido y Singapur aceleran la migración, y Chrome y Edge dejarán de confiar en las claves de CA P-256 el 15-3-2027. | Cuándo se publicarán los métodos, y cuánto adelantará el NIST sus fechas de 2030 y 2035. |
| Migrar el intercambio de claves cuesta poco y ya protege buena parte del tráfico web. | Cuándo estará listo para todos el ecosistema de certificados postcuánticos (MTC). |
| No existe ningún ordenador cuántico capaz de ejecutar Shor contra RSA-2048 o P-256. | Cuándo existirá. Las estimaciones de recursos bajan cada año. |

## 5. El experimento

El repositorio mide cuánta CPU cuesta la PQC frente a la clásica y cuántos bytes añade a TLS 1.3, comprueba con `openssl speed` que Python no distorsiona las medidas y ejecuta Shor y BB84.

La PQC se mide con [pyca/cryptography](https://cryptography.io/) 51, que trae ML-KEM y ML-DSA sobre OpenSSL 4.1. Para la parte cuántica elegimos [Qiskit](https://github.com/Qiskit/qiskit) y no PennyLane: el modo *stabilizer* de [Aer](https://github.com/Qiskit/qiskit-aer) simula BB84 con cientos de miles de qubits, y `UnitaryGate` y `QFTGate` encajan directamente con Shor. Así se usa ML-KEM-768 en Python:

```python
from cryptography.hazmat.primitives.asymmetric import mlkem

sk = mlkem.MLKEM768PrivateKey.generate()                       # cliente
pk = sk.public_key().public_bytes_raw()                        # 1184 bytes hacia el servidor
ss_srv, ct = mlkem.MLKEM768PublicKey.from_public_bytes(pk).encapsulate()  # servidor
ss_cli = sk.decapsulate(ct)                                    # 1088 bytes de vuelta
assert ss_cli == ss_srv                                        # 32 bytes compartidos
```

Si alguien manipula `ct`, `decapsulate` no lanza ninguna excepción: devuelve otro secreto (el «rechazo implícito» de FIPS 203), y el handshake falla más adelante. El híbrido de TLS combina los dos mundos:

```python
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519

# Cliente: un par de claves de cada tipo. Envía pk_mlkem ‖ pk_x25519 (1216 bytes)
sk_m, sk_x = mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
# Servidor: encapsula con ML-KEM y hace un ECDH efímero. Responde ct ‖ pk_efímera (1120 bytes)
ss_m, ct = sk_m.public_key().encapsulate()
eph = x25519.X25519PrivateKey.generate()
secreto_srv = ss_m + eph.exchange(sk_x.public_key())
# Cliente: desencapsula y completa el ECDH
secreto_cli = sk_m.decapsulate(ct) + sk_x.exchange(eph.public_key())
assert secreto_cli == secreto_srv  # 64 bytes; TLS 1.3 los pasa por HKDF
```

La metodología, en corto:

- Cada operación se mide como la usa una aplicación: encapsular incluye deserializar la clave pública, y en ECDH, generar la clave efímera y derivar el secreto.
- Se cronometran lotes de al menos 1 ms, tras un calentamiento y sin recolector de basura, y se publica el tiempo medio por operación.
- Los esquemas se intercalan en orden aleatorio durante tres pasadas, que difieren en una mediana de 1,2 % (como mucho, 19 %, en la generación de claves de RSA-3072).
- Una sonda nativa de X25519 al principio y al final vigila el estrangulamiento térmico; la deriva fue de −2,6 %.

## 6. Resultados

Las tablas las genera `python -m pqcbench report --update-readme`, así que no conviene editarlas a mano. Los cocientes entre esquemas son más estables que los valores absolutos.

### 6.1 Entorno

<!-- RESULTS:env:start -->
|  | Valor |
| :--- | :--- |
| Equipo | Mac17,4 · Apple M5 · 4 núcleos de rendimiento y 6 de eficiencia · 24 GiB |
| Sistema | macOS 27.2.1 (arm64) |
| Alimentación | AC Power · modo de bajo consumo: no |
| Python | 3.13.15 |
| Bibliotecas | cryptography 51.0.1 (OpenSSL 4.1.1 1 Dec 2026) · Qiskit 2.6.3 · Qiskit Aer 0.18.4 · NumPy 2.5.5 |
| OpenSSL nativo | OpenSSL 4.1.1 1 Dec 2026 (Library: OpenSSL 4.1.1 1 Dec 2026) |
| Perfil | asym: full, sym: full, tls: full, openssl: full, shor: full, bb84: full · semilla 2026 |
| Deriva (X25519 nativo) | 59 441 ops/s al empezar y 57 888 al acabar (−2,6 %) |
| Fecha | 2026-12-07 |
| Huella del código de medición (SHA-256 de `src/`, sin `report.py`) | `fb7687d8af7f3802` |
<!-- RESULTS:env:end -->

### 6.2 Intercambio de claves

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/kem_times-dark.png">
  <img alt="Tiempo por operación de RSA-2048, RSA-3072, ECDH P-256, X25519, ML-KEM-768, ML-KEM-1024 y X25519MLKEM768 en generación de claves, encapsulado y desencapsulado, en escala logarítmica" src="results/figures/kem_times.png" width="880">
</picture>

<!-- RESULTS:kem:start -->
| Esquema | Familia | ¿Resiste a Shor? | Generar claves | Encapsular | Desencapsular | Clave pública (B) | Encapsulado (B) |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| RSA-2048 | Clásica | No | 23,1 ms | 15,9 µs | 308 µs | 294 | 256 |
| RSA-3072 | Clásica | No | 84,3 ms | 28,1 µs | 886 µs | 422 | 384 |
| ECDH P-256 | Clásica | No | 8,88 µs | 36,8 µs | 26,9 µs | 65 | 65 |
| X25519 | Clásica | No | 13,8 µs | 29,1 µs | 15,2 µs | 32 | 32 |
| ML-KEM-768 | Postcuántica | Sí | 46,4 µs | 15,9 µs | 13,1 µs | 1184 | 1088 |
| ML-KEM-1024 | Postcuántica | Sí | 67,9 µs | 23,3 µs | 17,8 µs | 1568 | 1568 |
| X25519MLKEM768 | Híbrida | Sí | 60,9 µs | 45,4 µs | 28,6 µs | 1216 | 1120 |

<sub>Tiempo medio por operación (tiempo total entre número de operaciones), medido en lotes de ≥ 1 ms; una mediana de 743 lotes por operación; 3 pasadas en orden aleatorio. Dispersión entre pasadas: mediana 1,1 %, máxima 19,1 % (RSA-3072, generar claves).</sub>
<!-- RESULTS:kem:end -->

ML-KEM-768 encapsula en 15,9 µs y desencapsula en 13,1 µs, menos que X25519 (29,1 µs y 15,2 µs); solo genera claves más despacio (46,4 µs frente a 13,8 µs). En un handshake, el cliente genera y desencapsula y el servidor encapsula: 29,0 µs y 29,1 µs con X25519, y 89,5 µs y 45,4 µs con el híbrido. El sobrecoste, 77 µs, es irrelevante frente a los milisegundos de red. Lo lento es RSA-2048, que desencapsula en 308 µs (23 veces más que ML-KEM-768). El coste real está en los bytes: un intercambio X25519 mueve 64 bytes, y el híbrido, 2336.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/sizes-dark.png">
  <img alt="Bytes de clave pública más texto cifrado o firma de cada esquema clásico, postcuántico e híbrido" src="results/figures/sizes.png" width="880">
</picture>

### 6.3 Firmas

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/signature_times-dark.png">
  <img alt="Tiempo de generación de claves, firma y verificación de RSA-PSS, ECDSA P-256, Ed25519, ML-DSA-44, ML-DSA-65, ML-DSA-87 y la firma híbrida ML-DSA-44+Ed25519, en escala logarítmica" src="results/figures/signature_times.png" width="880">
</picture>

<!-- RESULTS:sig:start -->
| Esquema | Familia | ¿Resiste a Shor? | Generar claves | Firmar | Verificar | Clave pública (B) | Firma (B) |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| RSA-PSS-2048 | Clásica | No | 23,7 ms | 308 µs | 15,5 µs | 294 | 256 |
| RSA-PSS-3072 | Clásica | No | 73,6 ms | 886 µs | 27,6 µs | 422 | 384 |
| ECDSA P-256 | Clásica | No | 8,90 µs | 11,2 µs | 34,7 µs | 65 | 71 |
| Ed25519 | Clásica | No | 13,9 µs | 13,1 µs | 33,4 µs | 32 | 64 |
| ML-DSA-44 | Postcuántica | Sí | 32,5 µs | 132 µs | 31,2 µs | 1312 | 2420 |
| ML-DSA-65 | Postcuántica | Sí | 61,8 µs | 212 µs | 47,8 µs | 1952 | 3309 |
| ML-DSA-87 | Postcuántica | Sí | 80,6 µs | 248 µs | 76,3 µs | 2592 | 4627 |
| ML-DSA-44+Ed25519 | Híbrida | Sí | 46,9 µs | 142 µs | 64,9 µs | 1344 | 2484 |

<sub>Tiempo medio por operación (tiempo total entre número de operaciones), medido en lotes de ≥ 1 ms; una mediana de 732 lotes por operación; 3 pasadas en orden aleatorio. Dispersión entre pasadas: mediana 1,4 %, máxima 18,9 % (RSA-PSS-2048, generar claves).</sub>
<!-- RESULTS:sig:end -->

ML-DSA-44 tarda 12 veces más que ECDSA P-256 en firmar (132 µs frente a 11,2 µs), pero verifica igual de rápido (31,2 µs frente a 34,7 µs) y firma 2,3 veces más deprisa que RSA-PSS-2048. El problema es el tamaño: clave pública y firma suman 3732 bytes con ML-DSA-44 y 136 con ECDSA.

### 6.4 TLS 1.3: cuántos bytes añade

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/tls_bytes-dark.png">
  <img alt="Bytes criptográficos que envía el servidor en un handshake TLS 1.3 para cada configuración, desglosados en key share, claves públicas y firmas, con la ventana inicial de congestión como referencia" src="results/figures/tls_bytes.png" width="880">
</picture>

<!-- RESULTS:tls:start -->
| Configuración | Key share cliente / servidor (B) | Bytes del servidor | Frente a la primera | ¿Cabe en la ventana inicial (14 480 B)? | CPU del servidor | CPU del cliente |
| :--- | ---: | ---: | ---: | :--- | ---: | ---: |
| X25519 + ECDSA P-256 | 32 / 32 | 574 | ×1,0 | Sí (1 segmento) | 40 µs | 200 µs |
| X25519 + RSA-2048 | 32 / 32 | 1532 | ×2,7 | Sí (2 segmentos) | 340 µs | 140 µs |
| X25519MLKEM768 + ECDSA P-256 | 1216 / 1120 | 1662 | ×2,9 | Sí (2 segmentos) | 57 µs | 260 µs |
| ML-KEM-768 + ML-DSA-44 | 1184 / 1088 | 15 856 | ×28 | No (11 segmentos) | 150 µs | 220 µs |
| ML-KEM-768 + ML-DSA-44 (SCT en ECDSA) | 1184 / 1088 | 11 160 | ×19 | Sí (8 segmentos) | 150 µs | 220 µs |
| ML-KEM-768 + ML-DSA-65 | 1184 / 1088 | 21 581 | ×38 | No (15 segmentos) | 230 µs | 300 µs |
| ML-KEM-1024 + ML-DSA-87 | 1568 / 1568 | 29 931 | ×52 | No (21 segmentos) | 270 µs | 470 µs |

<sub>CPU: tiempos medios medidos en Python. Servidor: encapsular y firmar el CertificateVerify. Cliente: generar claves, desencapsular y verificar 5 firmas (CertificateVerify, 2 certificados y 2 SCT).</sub>
<!-- RESULTS:tls:end -->

El modelo cuenta el material criptográfico que envía el servidor (key share, dos claves públicas y cinco firmas: la de la conexión, dos de certificados y dos SCT), sin metadatos, compresión ni reanudación.

- Con criptografía clásica son 574 bytes (1532 con RSA-2048), y con el híbrido que usan hoy los navegadores, 1662.
- Todo postcuántico con ML-DSA-44 son 15 856 (×28): más que la ventana inicial de TCP, 14 480 bytes ([RFC 6928](https://www.rfc-editor.org/info/rfc6928)), lo que cuesta un viaje de ida y vuelta más. En QUIC aprieta además el límite antiamplificación, el triple de lo recibido ([RFC 9000, § 8.1](https://www.rfc-editor.org/rfc/rfc9000.html#section-8.1)).
- Con los SCT en ECDSA, que elige el registro de transparencia, bajan a 11 160 y caben. Con ML-DSA-65 son 21 581, y con ML-KEM-1024 y ML-DSA-87, 29 931 (×52).

Lo difícil son las firmas. Por eso importan los [certificados Merkle](https://letsencrypt.org/2026/12/03/crypto-algorithms) (MTC), que sustituyen casi todas las firmas de la cadena por pruebas de inclusión en un árbol que el navegador ya conoce.

### 6.5 Python frente a código nativo

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/python_vs_native-dark.png">
  <img alt="Tiempo por operación medido desde Python frente al de openssl speed para los mismos algoritmos, con el cociente entre ambos" src="results/figures/python_vs_native.png" width="880">
</picture>

<!-- RESULTS:native:start -->
| Esquema | Operación | OpenSSL nativo | Python | Sobrecarga | Nota |
| :--- | :--- | ---: | ---: | ---: | :--- |
| ML-KEM-768 | Generar claves | 21,5 µs | 46,4 µs | ×2,2 |  |
| ML-KEM-768 | Encapsular | 14,3 µs | 15,9 µs | ×1,1 |  |
| ML-KEM-768 | Desencapsular | 22,4 µs | 13,1 µs | ×0,59 |  |
| ML-KEM-1024 | Generar claves | 32,4 µs | 67,9 µs | ×2,1 |  |
| ML-KEM-1024 | Encapsular | 19,5 µs | 23,3 µs | ×1,2 |  |
| ML-KEM-1024 | Desencapsular | 30,1 µs | 17,8 µs | ×0,59 |  |
| X25519MLKEM768 | Generar claves | 37,0 µs | 60,9 µs | ×1,6 |  |
| X25519MLKEM768 | Encapsular | 47,0 µs | 45,4 µs | ×0,97 |  |
| X25519MLKEM768 | Desencapsular | 40,6 µs | 28,6 µs | ×0,70 |  |
| X25519 | Generar claves | 14,8 µs | 13,8 µs | ×0,93 | OpenSSL mide DHKEM (RFC 9180) |
| X25519 | Encapsular | 33,8 µs | 29,1 µs | ×0,86 | OpenSSL mide DHKEM (RFC 9180), que añade HKDF |
| X25519 | Desencapsular | 17,0 µs | 15,2 µs | ×0,89 | OpenSSL: solo la derivación |
| ECDH P-256 | Desencapsular | 22,7 µs | 26,9 µs | ×1,2 | OpenSSL: solo la derivación |
| RSA-2048 | Encapsular | 8,73 µs | 15,9 µs | ×1,8 | Python usa OAEP; OpenSSL, RSASVE |
| RSA-2048 | Desencapsular | 304 µs | 308 µs | ×1,0 | Python usa OAEP; OpenSSL, RSASVE |
| RSA-PSS-2048 | Generar claves | 23,1 ms | 23,7 ms | ×1,0 |  |
| RSA-PSS-2048 | Firmar | 304 µs | 308 µs | ×1,0 | Python usa PSS |
| RSA-PSS-2048 | Verificar | 7,95 µs | 15,5 µs | ×2,0 | Python usa PSS |
| RSA-PSS-3072 | Firmar | 878 µs | 886 µs | ×1,0 | Python usa PSS |
| RSA-PSS-3072 | Verificar | 16,8 µs | 27,6 µs | ×1,6 | Python usa PSS |
| ML-DSA-44 | Generar claves | 36,5 µs | 32,5 µs | ×0,89 |  |
| ML-DSA-44 | Firmar | 188 µs | 132 µs | ×0,70 |  |
| ML-DSA-44 | Verificar | 37,8 µs | 31,2 µs | ×0,82 |  |
| ML-DSA-65 | Generar claves | 69,0 µs | 61,8 µs | ×0,90 |  |
| ML-DSA-65 | Firmar | 307 µs | 212 µs | ×0,69 |  |
| ML-DSA-65 | Verificar | 59,1 µs | 47,8 µs | ×0,81 |  |
| ML-DSA-87 | Generar claves | 93,4 µs | 80,6 µs | ×0,86 |  |
| ML-DSA-87 | Firmar | 359 µs | 248 µs | ×0,69 |  |
| ML-DSA-87 | Verificar | 94,5 µs | 76,3 µs | ×0,81 |  |
| ECDSA P-256 | Firmar | 9,88 µs | 11,2 µs | ×1,1 |  |
| ECDSA P-256 | Verificar | 29,9 µs | 34,7 µs | ×1,2 |  |
| Ed25519 | Firmar | 14,9 µs | 13,1 µs | ×0,88 |  |
| Ed25519 | Verificar | 37,0 µs | 33,4 µs | ×0,90 |  |

<sub>Sobrecarga mediana del binding: ×0,93.</sub>
<!-- RESULTS:native:end -->

La mediana del cociente entre Python y `openssl speed` es ×0,93 (de ×0,59 a ×2,2): el trabajo lo hace el mismo código C de OpenSSL 4.1.1, y las diferencias reflejan qué incluye cada bucle. Los cocientes entre algoritmos son, por tanto, algorítmicos. `openssl speed` mide también SLH-DSA, que pyca no expone: la variante 128f firma en 2,79 ms y verifica en 172 µs, y la 128s tarda 57,4 ms en firmar.

<details>
<summary>Todas las medidas de <code>openssl speed</code></summary>

<!-- RESULTS:openssl:start -->
| Algoritmo | Generar claves | Encapsular / firmar | Desencapsular / verificar / derivar |
| :--- | ---: | ---: | ---: |
| ML-KEM-512 | 13,1 µs | 9,85 µs | 15,7 µs |
| ML-KEM-768 | 21,5 µs | 14,3 µs | 22,4 µs |
| ML-KEM-1024 | 32,4 µs | 19,5 µs | 30,1 µs |
| X25519MLKEM768 | 37,0 µs | 47,0 µs | 40,6 µs |
| X25519 (DHKEM) | 14,8 µs | 33,8 µs | 18,1 µs |
| X25519 (ECDH) | — | — | 17,0 µs |
| ECDH P-256 | — | — | 22,7 µs |
| RSA-2048 (KEM RSASVE) | 22,0 ms | 8,73 µs | 304 µs |
| RSA-3072 (KEM RSASVE) | 97,1 ms | 18,0 µs | 879 µs |
| ML-DSA-44 | 36,5 µs | 188 µs | 37,8 µs |
| ML-DSA-65 | 69,0 µs | 307 µs | 59,1 µs |
| ML-DSA-87 | 93,4 µs | 359 µs | 94,5 µs |
| SLH-DSA-SHA2-128f | 122 µs | 2,79 ms | 172 µs |
| SLH-DSA-SHA2-128s | 7,57 ms | 57,4 ms | 58,1 µs |
| ECDSA P-256 | — | 9,88 µs | 29,9 µs |
| Ed25519 | — | 14,9 µs | 37,0 µs |
| RSA-2048 (firma) | 23,1 ms | 304 µs | 7,95 µs |
| RSA-3072 (firma) | 84,8 ms | 878 µs | 16,8 µs |

<sub>OpenSSL 4.1.1 1 Dec 2026 (Library: OpenSSL 4.1.1 1 Dec 2026), `openssl speed -elapsed -mr`, un proceso.</sub>
<!-- RESULTS:openssl:end -->

</details>

### 6.6 Simétrica: AES-256 frente a Grover

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/symmetric-dark.png">
  <img alt="Rendimiento en GB/s de AES-128-GCM, AES-256-GCM, ChaCha20-Poly1305, SHA-256, SHA-384 y SHA3-256 con mensajes de 16 KiB y 1 MiB" src="results/figures/symmetric.png" width="880">
</picture>

<!-- RESULTS:sym:start -->
| Algoritmo | Tipo | Seguridad frente a Grover | 16 KiB (GB/s) | 1 MiB (GB/s) |
| :--- | :--- | :--- | ---: | ---: |
| AES-128-GCM | AEAD | ≈64 bits frente a Grover (teórico) | 10,30 | 12,18 |
| AES-256-GCM | AEAD | ≈128 bits frente a Grover | 8,95 | 10,36 |
| ChaCha20-Poly1305 | AEAD | ≈128 bits frente a Grover | 2,33 | 2,43 |
| SHA-256 | Hash | colisiones: ≈128 bits | 3,15 | 3,43 |
| SHA-384 | Hash | colisiones: ≈192 bits | 1,85 | 1,94 |
| SHA3-256 | Hash | colisiones: ≈128 bits | 1,14 | 1,18 |
<!-- RESULTS:sym:end -->

Con mensajes de 1 MiB, AES-256-GCM cifra a 10,36 GB/s y AES-128-GCM a 12,18 GB/s: doblar la clave resta un 15 % de rendimiento. ChaCha20-Poly1305, sin instrucciones dedicadas en el procesador, se queda en 2,43 GB/s.

### 6.7 Shor en Qiskit: la amenaza, a escala de juguete

Para un N de *n* bits, el circuito usa 2*n* qubits de conteo y *n* de trabajo, y las fracciones continuas recuperan el orden *r* de lo medido. Con N = 15 y a = 7 bastan 12 qubits: los cuatro picos dan r = 4, y mcd(7² ± 1, 15) = 3 y 5.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/shor_histogram-dark.png">
  <img alt="Histograma de las medidas del registro de conteo de Shor para N = 15 y a = 7, con cuatro picos equiespaciados" src="results/figures/shor_histogram.png" width="880">
</picture>

Es un **Shor «compilado»**: cada multiplicador es una matriz construida clásicamente, lo que exige saber calcular de antemano lo que el circuito promete. [Smolin, Smith y Vargo](https://arxiv.org/abs/1301.7007) explicaron en 2013 por qué estas demostraciones no prueban nada sobre la factorización real.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/shor_scaling-dark.png">
  <img alt="Tiempo y memoria de la simulación de Shor según los bits de N, frente al tiempo de la factorización clásica" src="results/figures/shor_scaling.png" width="880">
</picture>

<!-- RESULTS:shor:start -->
| N | Bits | Qubits | Bases probadas | Éxito por shot | Simulación por base | Vector de estado | Pico de memoria |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 15 | 4 | 12 | 6 | 67 % | 1,8 ms | 64 KiB | 136 MiB |
| 21 | 5 | 15 | 10 | 42 % | 11 ms | 512 KiB | 145 MiB |
| 33 | 6 | 18 | 3 | 52 % | 180 ms | 4 MiB | 182 MiB |
| 35 | 6 | 18 | 3 | 79 % | 170 ms | 4 MiB | 181 MiB |
| 39 | 6 | 18 | 3 | 53 % | 170 ms | 4 MiB | 182 MiB |
| 51 | 6 | 18 | 3 | 88 % | 81 ms | 4 MiB | 181 MiB |
| 55 | 6 | 18 | 3 | 78 % | 170 ms | 4 MiB | 182 MiB |
| 57 | 6 | 18 | 3 | 52 % | 180 ms | 4 MiB | 182 MiB |
| 65 | 7 | 21 | 2 | 80 % | 2,0 s | 32 MiB | 337 MiB |
| 77 | 7 | 21 | 2 | 40 % | 3,2 s | 32 MiB | 338 MiB |
| 91 | 7 | 21 | 2 | 42 % | 3,1 s | 32 MiB | 337 MiB |
| 119 | 7 | 21 | 2 | 72 % | 3,1 s | 32 MiB | 337 MiB |
| 143 | 8 | 24 | 1 | 80 % | 61 s | 256 MiB | 994 MiB |

<sub>Éxito por shot: fracción de medidas cuyo orden r da un factor no trivial (media sobre las bases probadas).</sub>
<!-- RESULTS:shor:end -->

<!-- RESULTS:shor_gates:start -->
| N | Qubits del multiplicador | CNOT | Puertas en total | Profundidad | Multiplicadores en el circuito |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 15 | 5 | 236 | 1672 | 977 | 8 |
| 21 | 6 | 1004 | 6826 | 4035 | 10 |
| 33 | 7 | 4140 | 27 556 | 16 380 | 12 |
| 65 | 8 | 16 812 | 110 759 | 66 048 | 14 |
| 143 | 9 | 67 756 | 444 076 | 265 219 | 16 |

<sub>Un multiplicador controlado sintetizado como matriz densa (puertas cx, rz, sx y x). No es una estimación de recursos de Shor.</sub>
<!-- RESULTS:shor_gates:end -->

<!-- RESULTS:factoring:start -->
| Bits de N | Ejemplo de N | División por tentativa | Pollard–Brent |
| ---: | ---: | ---: | ---: |
| 12 | 2419 | 550 ns | 6,4 µs |
| 16 | 54 731 | 2,2 µs | 6,8 µs |
| 20 | 771 041 | 11 µs | 9,8 µs |
| 24 | 9 380 027 | 40 µs | 13 µs |
| 28 | 145 675 609 | 150 µs | 13 µs |
| 32 | 2 903 697 151 | 620 µs | 64 µs |
| 40 | 735 545 023 237 | 9,9 ms | 160 µs |
| 48 | 188 624 082 896 303 | 150 ms | 580 µs |
| 56 | 36 781 569 923 242 168 | — | 2,5 ms |
| 64 | 9 974 591 329 276 137 472 | — | 6,3 ms |
| 72 | 3 073 608 484 171 228 905 472 | — | 26 ms |
| 80 | 673 579 082 552 535 037 247 488 | — | 140 ms |

<sub>Mediana sobre semiprimos aleatorios con dos factores de tamaño parecido, Python puro y un núcleo.</sub>
<!-- RESULTS:factoring:end -->

Factorizamos 13 números, del 15 al 143. De 7 a 8 bits, el tiempo de simulación se multiplica por 20 (tres qubits más, ocho veces más estado), y N = 143 necesita 24 qubits, 61 s y 994 MiB. Su multiplicador denso se sintetiza en 67 756 CNOT, que no son una estimación de recursos: una permutación arbitraria crece como 4<sup>*n*</sup>, y circuitos reales como el de [Beauregard](https://arxiv.org/abs/quant-ph/0205095), con 2*n* + 3 qubits, son polinómicos. Las cifras que importan son las de [§ 3.1](#31-la-amenaza-cuántica).

### 6.8 BB84: criptografía cuántica, con letra pequeña

Alice envía qubits en bases aleatorias y Bob los mide en bases aleatorias. Se quedan con las coincidencias, más o menos la mitad, y sacrifican un 20 % para estimar la tasa de error (QBER). Corrigen con un Cascade simplificado, que revela 1,15 veces el mínimo teórico (de 1,09 a 1,21), verifican con un hash de 64 bits y amplifican la privacidad con un hash de Toeplitz. La longitud final sigue la cota de clave finita de [Tomamichel et al.](https://arxiv.org/abs/1103.4130), con ε = 10<sup>−10</sup>.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/bb84_qber-dark.png">
  <img alt="QBER medido frente a la fracción de qubits que intercepta Eve, con la recta teórica del 25 por ciento y el umbral de aborto" src="results/figures/bb84_qber.png" width="880">
</picture>

<!-- RESULTS:bb84:start -->
| Escenario | QBER teórico | QBER medido | Bits para clave | Eficiencia de la CE (f) | Bits finales | Resultado |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| Sin espía ni ruido | 0,0 % | 0,0 % | 19 946 | — | 11 894 | Claves idénticas |
| Ruido λ = 0,04 | 2,0 % | 1,9 % | 19 918 | 1,14 | 7459 | Claves idénticas |
| Ruido λ = 0,10 | 5,0 % | 5,3 % | 19 952 | 1,20 | 1549 | Claves idénticas |
| Ruido λ = 0,16 | 8,0 % | 8,2 % | 20 012 | — | 0 | Aborta |
| Eve intercepta el 10 % | 2,5 % | 2,5 % | 20 073 | 1,14 | 6189 | Claves idénticas |
| Eve intercepta el 30 % | 7,5 % | 7,2 % | 19 958 | 1,20 | 0 | Aborta |
| Eve intercepta el 100 % | 25,0 % | 23,9 % | 20 030 | — | 0 | Aborta |

<sub>50 000 qubits enviados por ejecución; primera semilla de cada escenario. f = bits que revela Cascade / (n·h(QBER real de la clave)), sin contar los 64 de la verificación; 1 sería el límite de Shannon.</sub>
<!-- RESULTS:bb84:end -->

De media en tres ejecuciones por escenario (la tabla muestra solo la primera), si Eve intercepta y reenvía todos los qubits, el QBER llega al 25,1 % (la teoría da un 25 %). Con 50 000 qubits, si intercepta el 10 %, el QBER es del 2,6 % y aún salen 6144 bits de clave, frente a 11 886 sin Eve; desde el 30 %, el protocolo aborta.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/bb84_key_fraction-dark.png">
  <img alt="Fracción de clave final por qubit enviado frente al QBER del canal, medida y teórica" src="results/figures/bb84_key_fraction.png" width="880">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/bb84_key_length-dark.png">
  <img alt="Bits de clave final según el número de qubits enviados con un QBER cercano al 1 por ciento, con el punto en que se alcanzan 256 bits" src="results/figures/bb84_key_length.png" width="880">
</picture>

<!-- RESULTS:bb84_length:start -->
| Qubits enviados | Bits tamizados | QBER medido | Bits finales (media) | Bits finales por qubit | Ejecuciones abortadas |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2000 | 990 | 0,67 % | 0 | 0,000 | 100 % |
| 4000 | 1966 | 1,10 % | 0 | 0,000 | 100 % |
| 8000 | 4039 | 0,95 % | 388 | 0,048 | 0 % |
| 16 000 | 8038 | 0,81 % | 1802 | 0,113 | 0 % |
| 32 000 | 15 958 | 0,99 % | 5194 | 0,162 | 0 % |
| 64 000 | 32 016 | 1,23 % | 12 433 | 0,194 | 0 % |
| 128 000 | 63 924 | 0,94 % | 29 847 | 0,233 | 0 % |
<!-- RESULTS:bb84_length:end -->

Con 19 994 bits de clave, solo queda clave positiva hasta un QBER del 6,3 %, cuando el límite asintótico es del 9,6 %. Con un QBER cercano al 1 %, 4000 qubits no dan nada, 8000 dan 388 bits y hacen falta unos 7100 para 256 bits. X25519 lo resuelve con 64 bytes.

Y la letra pequeña: nuestros qubits no se pierden, cuando una fibra real pierde la mayoría con la distancia; Eve usa el ataque más débil; no hay estados señuelo, y BB84 exige un canal clásico autenticado, es decir, firmas. Según la prensa especializada, la NSA no recomienda la QKD para sistemas de seguridad nacional, aunque hay quien [lo discute](https://arxiv.org/abs/2308.07082).

## 7. Conclusión

1. **Hay que migrar ya el intercambio de claves.** Es barato, está estandarizado, viene activado en los principales clientes y es la parte con riesgo retroactivo. Si tu TLS o tu SSH no negocian X25519MLKEM768 o `mlkem768x25519-sha256`, ese es el primer ticket.
2. **Las firmas se planifican, no se improvisan.** ML-DSA en toda la cadena multiplica el tamaño del handshake, y los MTC llegan en 2027. Lo urgente es clásico: salir de las CA con claves P-256 antes del 15 de marzo de 2027.
3. **El «AI-Day» no cambia la dirección, sino las barras de error.** Si un modelo encuentra una debilidad que siempre estuvo ahí, puede encontrarla en cualquier supuesto: híbridos, diversidad y agilidad.
4. **El secretismo tiene un coste.** Pedir una migración sin explicar por qué es aceptable unos meses, no indefinidamente: hay que exigir una fecha de divulgación.
5. **La QKD no es la solución para Internet.** Sirve en nichos con enlaces dedicados, no como sustituta de la PQC.

**Lista de comprobación**

- [ ] **Inventario.** Localiza dónde usas RSA, ECDH, ECDSA y Ed25519 (bibliotecas, certificados, claves SSH, tokens, firmware, copias de seguridad) y prioriza con la desigualdad de Mosca.
- [ ] **TLS.** Activa X25519MLKEM768 y compruébalo con `openssl s_client -groups X25519MLKEM768 -connect ejemplo.com:443`.
- [ ] **SSH.** Usa OpenSSH 10.0 o posterior; desde la 10.1 avisa si se negocia un intercambio no postcuántico.
- [ ] **Certificados.** Asegúrate de que ninguna CA de tu cadena usa P-256 antes del 15 de marzo de 2027; el aviso de Chrome pide P-384 o RSA de 3072 bits o más. Prepara tu cliente ACME para los MTC.
- [ ] **Simétrica.** Usa AES-256-GCM y SHA-384 para los datos de vida larga.
- [ ] **Agilidad.** Trata los algoritmos como configuración, versiona los formatos, ensaya la rotación de claves y raíces y evita fijar claves (*pinning*).
- [ ] **Implementaciones.** Usa bibliotecas mantenidas y de tiempo constante, y no escribas tu propia criptografía.

## 8. Cómo reproducir

Hace falta macOS o Linux con [uv](https://docs.astral.sh/uv/) (el proyecto fija Python 3.13) y, para la parte nativa, `openssl` 3.5 o posterior; si no es el del `PATH`, indica su ruta en `PQCBENCH_OPENSSL`.

```bash
uv sync --frozen
```

Perfil rápido, que tardó 32 s en esta máquina:

```bash
uv run --frozen python -m pqcbench all --quick
```

Perfil completo, que tardó 6,5 minutos y actualiza las tablas de este README; las cifras del texto siguen siendo las de nuestra ejecución:

```bash
uv run --frozen python -m pqcbench all --full --update-readme
```

Tests:

```bash
uv run --frozen pytest
```

Recorrido interactivo, ya ejecutado, con ML-KEM, el híbrido, ML-DSA, Shor para N = 15 y BB84 con y sin Eve:

```bash
uv run --frozen --extra notebook jupyter lab notebooks/demo.ipynb
```

Cada parte se ejecuta también por separado (`classical`, `pqc`, `symmetric`, `tls`, `openssl`, `shor`, `bb84` o `report`).

```
├── src/pqcbench/
│   ├── harness.py         medición por lotes, estadísticos y sonda de deriva
│   ├── env.py             CPU, SO, alimentación, versiones y huella del código
│   ├── classical.py       RSA, ECDH, ECDSA y Ed25519
│   ├── pqc.py             ML-KEM, ML-DSA y los dos híbridos
│   ├── symmetric.py       AES-GCM, ChaCha20-Poly1305 y funciones hash
│   ├── tls_model.py       bytes del handshake TLS 1.3
│   ├── openssl_speed.py   openssl speed y su intérprete
│   ├── quantum/shor.py    Shor «compilado» y factorización clásica
│   ├── quantum/bb84.py    BB84 con Aer y su posprocesado
│   └── report.py          figuras, tablas y resumen
├── notebooks/demo.ipynb   recorrido interactivo
├── results/               CSV, environment.json, summary.json y figuras
└── tests/                 pytest
```

**Limitaciones.** Todo sale de una sola máquina, un MacBook Air M5 sin ventilador: los valores absolutos cambiarán en la tuya; los cocientes, mucho menos. El modelo de TLS solo cuenta material criptográfico, Shor es «compilado» y BB84 es ideal. No es una auditoría de seguridad, y el código de las demos no está pensado para producción.

## 9. Referencias

Todas las fuentes se consultaron el 7 de diciembre de 2026.

**El post y las declaraciones**

- @AnthropicAI, [declaración conjunta sobre la transición a la criptografía postcuántica](https://x.com/AnthropicAI/status/2128328091781226844), post en X, 3-12-2026.
- Anthropic, [Joint statement on transition to post-quantum cryptography](https://www.anthropic.com/news/joint-statement-post-quantum-cryptography), 2-12-2026. Misma declaración en [OpenAI](https://openai.com/index/joint-statement-post-quantum-cryptography/).
- Google (Heather Adkins), [Supporting the U.S. government's guidance on post-quantum cryptography](https://blog.google/innovation-and-ai/technology/safety-security/post-quantum-cryptography-statement/), 3-12-2026.
- OpenAI y Anthropic, [Joint statement on recent advances in cryptography](https://openai.com/index/joint-statement-recent-advances-cryptography/), 5-12-2026. También en [Anthropic](https://www.anthropic.com/news/joint-statement-cryptography).
- @AnthropicAI, [post sobre los artículos de retículos](https://x.com/AnthropicAI/status/2127538548119339339), 30-11-2026.
- Anthropic, [Four papers on lattices: a Lean 4 formalization](https://github.com/anthropics/formal-math/tree/main/lattices), GitHub, 2026.
- Cryptography Incident Review Group, [Initial Assessment of Anthropic's Findings on Lattice Cryptography](https://cirg.org/statements/1/), 30-11-2026.
- Anthropic Frontier Red Team, [Discovering cryptographic weaknesses with Claude](https://www.anthropic.com/research/discovering-cryptographic-weaknesses), 28-7-2026.

**Gobiernos y estándares**

- ONCD, NSA y CISA, [Joint Statement on Recent Advances in Cryptographic and Cybersecurity Capabilities](https://www.cisa.gov/news-events/news/joint-statement-recent-advances-cryptographic-and-cybersecurity-capabilities), 2-12-2026 ([PDF de la Casa Blanca](https://www.whitehouse.gov/wp-content/uploads/2026/12/Encryption-Statement.pdf)).
- Casa Blanca, [Executive Order 14412: Securing the Nation Against Advanced Cryptographic Attacks](https://www.whitehouse.gov/presidential-actions/2026/06/securing-the-nation-against-advanced-cryptographic-attacks/), 22-6-2026.
- NIST, [Statement on Implications of Recent Research on Cryptographic Security](https://www.nist.gov/pqc/nist-statement-implications-recent-research-cryptographic-security), 3-12-2026.
- NIST, [IR 8547: Transition to Post-Quantum Cryptography Standards](https://csrc.nist.gov/pubs/ir/8547/final), 27-10-2026.
- NIST, [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) y [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final), 13-8-2024; [estado de la estandarización](https://csrc.nist.gov/projects/post-quantum-cryptography/post-quantum-cryptography-standardization); [selección de HQC](https://www.nist.gov/news-events/news/2025/03/nist-selects-hqc-fifth-algorithm-post-quantum-encryption), 11-3-2025.
- NCSC, [NCSC advises urgent action on migration to post-quantum cryptography](https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography), 2-12-2026, y [Timelines for migration to post-quantum cryptography](https://www.ncsc.gov.uk/guidance/pqc-migration-timelines), 20-3-2025.
- Cyber Security Agency of Singapore, [Recent Post-Quantum Cryptography Research Findings Emphasise Need to Accelerate Quantum-Safe Migration](https://www.csa.gov.sg/alerts-and-advisories/advisories/ad-2026-020/), 4-12-2026.
- IETF, [RFC 10024: Post-Quantum Traditional (PQ/T) Hybrid Key Agreement Mechanisms for TLS 1.3](https://www.rfc-editor.org/info/rfc10024), agosto de 2026; [RFC 6928](https://www.rfc-editor.org/info/rfc6928), 2013; [RFC 9000](https://www.rfc-editor.org/info/rfc9000), 2021.

**Industria**

- Chrome Security Team, [Keeping HTTPS Connections Safe in Chrome](https://blog.google/security/keeping-https-connections-safe-in-chrome/), 3-12-2026, y [aviso del Chrome Root Program en CCADB](https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ), 4-12-2026.
- Microsoft Edge Team, [Post-quantum certificate changes coming to Microsoft Edge](https://blogs.windows.com/msedgedev/2026/12/04/post-quantum-certificate-changes-coming-to-microsoft-edge/), 4-12-2026.
- Google Trust Services, [December 2026 issuing CA defaults](https://developers.google.com/public-key-infrastructure/updates/december2026-issuing-ca-defaults), 3-12-2026.
- Let's Encrypt (Josh Aas), [Cryptographic Algorithm Plans and Recommendations](https://letsencrypt.org/2026/12/03/crypto-algorithms), 3-12-2026.
- Cloudflare, [Cloudflare will be fully post-quantum in 2027](https://blog.cloudflare.com/project-quantum-leap/), 3-12-2026, y [Post-quantum cryptography is still safe](https://blog.cloudflare.com/pq-is-still-safe/), 1-12-2026.
- Mozilla (Dennis Jackson y John Schanck), [Accelerating our post-quantum transition](https://blog.mozilla.org/en/mozilla/post-quantum-transition/), 3-12-2026.
- Apple, [Prepare your network for quantum-secure encryption in TLS](https://support.apple.com/en-us/122756), 2026.
- Google Security Blog, [A new path for Kyber on the web](https://security.googleblog.com/2024/09/a-new-path-for-kyber-on-web.html), 13-9-2024.
- [Notas de OpenSSL 3.5](https://openssl-library.org/news/openssl-3.5-notes/), 2025, y [notas de versión de OpenSSH](https://www.openssh.org/releasenotes.html).

**Investigación**

- P. W. Shor, [Polynomial-Time Algorithms for Prime Factorization and Discrete Logarithms on a Quantum Computer](https://arxiv.org/abs/quant-ph/9508027), SIAM J. Comput. 26, 1997.
- L. K. Grover, [A fast quantum mechanical algorithm for database search](https://arxiv.org/abs/quant-ph/9605043), STOC 1996.
- S. Beauregard, [Circuit for Shor's algorithm using 2n+3 qubits](https://arxiv.org/abs/quant-ph/0205095), Quantum Inf. Comput. 3, 2003.
- J. A. Smolin, G. Smith y A. Vargo, [Pretending to factor large numbers on a quantum computer](https://arxiv.org/abs/1301.7007), publicado en Nature 499, 2013.
- C. Gidney, [How to factor 2048 bit RSA integers with less than a million noisy qubits](https://arxiv.org/abs/2505.15917), 2025.
- R. Babbush et al., [Securing Elliptic Curve Cryptocurrencies against Quantum Vulnerabilities: Resource Estimates and Mitigations](https://eprint.iacr.org/2026/625), IACR ePrint 2026/625.
- M. Mosca, [Cybersecurity in an era with quantum computers: will we be ready?](https://eprint.iacr.org/2015/1075), IACR ePrint 2015/1075.
- W. Castryck y T. Decru, [An efficient key recovery attack on SIDH](https://eprint.iacr.org/2022/975), EUROCRYPT 2023.
- W. Beullens, [Breaking Rainbow Takes a Weekend on a Laptop](https://eprint.iacr.org/2022/214), CRYPTO 2022.
- D. J. Bernstein et al., [KyberSlash: Exploiting secret-dependent division timings in Kyber implementations](https://eprint.iacr.org/2024/1049), TCHES 2025.
- C. H. Bennett y G. Brassard, [Quantum cryptography: Public key distribution and coin tossing](https://arxiv.org/abs/2003.06557), reedición en Theor. Comput. Sci. 560, 2014 (original de 1984).
- G. Brassard y L. Salvail, [Secret-Key Reconciliation by Public Discussion](https://doi.org/10.1007/3-540-48285-7_35), EUROCRYPT 1993.
- M. Tomamichel, C. C. W. Lim, N. Gisin y R. Renner, [Tight finite-key analysis for quantum cryptography](https://arxiv.org/abs/1103.4130), Nat. Commun. 3, 2012.
- D. Sych et al., [Applicability of QKD: TerraQuantum view on the NSA's scepticism](https://arxiv.org/abs/2308.07082), 2023.

**Prensa y opinión**

- Al Jazeera (John Power), [Anthropic unveils method to theoretically break post-quantum encryption](https://www.aljazeera.com/economy/2026/12/1/anthropic-unveils-algorithm-that-could-theoretically-break-post-quantum-enc), 1-12-2026, y [Tech giants urge shift to post-quantum encryption after US gov't warning](https://www.aljazeera.com/economy/2026/12/3/tech-giants-urge-shift-to-post-quantum-encryption-after-us-govt-warning), 3-12-2026.
- Breaking Defense (Sydney J. Freedberg Jr.), [NSA urges 'immediate' shift to post-quantum encryption for National Security Systems](https://breakingdefense.com/2026/12/nsa-urges-immediate-shift-to-post-quantum-encryption-for-national-security-systems/), 2-12-2026.
- Defense One (David DiMolfetta y Grace Dille), [Post-post-quantum encryption? Research suggests AI might break some 'unbreakable' algorithms](https://www.defenseone.com/threats/2026/12/anthropic-research-raises-questions-about-security-post-quantum-encryption/417494/), 1-12-2026.
- CIO (Prasanth Aby Thomas), [Anthropic's AI-driven cryptography breakthrough puts enterprise crypto-agility to the test](https://www.cio.com/article/4255098/anthropics-ai-driven-cryptography-breakthrough-puts-enterprise-crypto-agility-to-the-test-2.html), 1-12-2026.
- Shafi Goldwasser, [In the age of AI and quantum computing, we need more cryptography, not less](https://fortune.com/2026/12/04/ai-quantum-computing-cryptography-goldwasser-anthropic-lattice/), Fortune, 4-12-2026.
- The Quantum Insider, [NSA Urges National Security Systems to Accelerate Post-Quantum Cryptography Migration](https://thequantuminsider.com/2026/12/02/nsa-faster-post-quantum-cryptography-migration/), 2-12-2026. Lo citamos porque el aviso de la NSA no fue accesible.

**Herramientas**

- [pyca/cryptography](https://cryptography.io/), [Qiskit](https://github.com/Qiskit/qiskit), [Qiskit Aer](https://github.com/Qiskit/qiskit-aer), [OpenSSL](https://openssl-library.org/) y [uv](https://docs.astral.sh/uv/).

## 10. Licencias

- **Código** (`src/`, `tests/` y `notebooks/`): [MIT](LICENSE).
- **Texto y figuras** (este README y `results/figures/`): [CC BY 4.0](LICENSE-CONTENIDO.md). Puedes reutilizarlos citando a «VirtualCave» y enlazando este repositorio.
- Las marcas citadas pertenecen a sus dueños. El post de X se enlaza y se resume, pero no se reproduce.
