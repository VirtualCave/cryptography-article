# Tablas generadas

## env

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

## kem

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

## sig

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

## tls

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

## native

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

## openssl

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

## sym

| Algoritmo | Tipo | Seguridad frente a Grover | 16 KiB (GB/s) | 1 MiB (GB/s) |
| :--- | :--- | :--- | ---: | ---: |
| AES-128-GCM | AEAD | ≈64 bits frente a Grover (teórico) | 10,30 | 12,18 |
| AES-256-GCM | AEAD | ≈128 bits frente a Grover | 8,95 | 10,36 |
| ChaCha20-Poly1305 | AEAD | ≈128 bits frente a Grover | 2,33 | 2,43 |
| SHA-256 | Hash | colisiones: ≈128 bits | 3,15 | 3,43 |
| SHA-384 | Hash | colisiones: ≈192 bits | 1,85 | 1,94 |
| SHA3-256 | Hash | colisiones: ≈128 bits | 1,14 | 1,18 |

## shor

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

## shor_gates

| N | Qubits del multiplicador | CNOT | Puertas en total | Profundidad | Multiplicadores en el circuito |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 15 | 5 | 236 | 1672 | 977 | 8 |
| 21 | 6 | 1004 | 6826 | 4035 | 10 |
| 33 | 7 | 4140 | 27 556 | 16 380 | 12 |
| 65 | 8 | 16 812 | 110 759 | 66 048 | 14 |
| 143 | 9 | 67 756 | 444 076 | 265 219 | 16 |

<sub>Un multiplicador controlado sintetizado como matriz densa (puertas cx, rz, sx y x). No es una estimación de recursos de Shor.</sub>

## factoring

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

## bb84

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

## bb84_length

| Qubits enviados | Bits tamizados | QBER medido | Bits finales (media) | Bits finales por qubit | Ejecuciones abortadas |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2000 | 990 | 0,67 % | 0 | 0,000 | 100 % |
| 4000 | 1966 | 1,10 % | 0 | 0,000 | 100 % |
| 8000 | 4039 | 0,95 % | 388 | 0,048 | 0 % |
| 16 000 | 8038 | 0,81 % | 1802 | 0,113 | 0 % |
| 32 000 | 15 958 | 0,99 % | 5194 | 0,162 | 0 % |
| 64 000 | 32 016 | 1,23 % | 12 433 | 0,194 | 0 % |
| 128 000 | 63 924 | 0,94 % | 29 847 | 0,233 | 0 % |
