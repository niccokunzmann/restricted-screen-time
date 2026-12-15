---
title: Detalles
weight: 20
nav: false
---

Todo sobre Child Time Keeper en detalle. La versión corta está en
[Cómo funciona](../how-it-works/).

## Configuración {#setting-up}

1. Instala e inicia la app. Se registra para iniciarse en cada inicio de sesión.
2. Registra la primera sesión: la app muestra **dos códigos QR**, el código de
   desbloqueo de la sesión y el código de ajustes del ordenador. Escanea los dos
   con la aplicación de autenticación. Las entradas llevan el nombre de la
   sesión, su tiempo y el portátil, por ejemplo
   `Unlock Homework (30 min) kid@laptop`.
3. Introduce el código actual de las dos entradas para confirmar. Se abren los
   ajustes.

Las sesiones que añadas después solo reciben su propio código de desbloqueo:
hay un único código de ajustes para todas.

## Cuando se acaba el tiempo {#when-the-time-is-up}

La app pasa a pantalla completa y se queda por encima de todo. Hay un periodo
de gracia (60 segundos por defecto) para introducir un nuevo código de
desbloqueo. La cuenta atrás solo aparece en los últimos segundos (20 por
defecto). Cuando termina el periodo de gracia, se ejecuta la acción
configurada: **bloquear la pantalla**, **suspensión**, **cerrar sesión**,
**reiniciar** o **apagar**, o nada (la opción por defecto: la pantalla de
bloqueo se queda). Debajo de la cuenta atrás, la pantalla indica lo que va a
pasar, por ejemplo "10 segundos para apagar". Después de desbloquear o
reactivar el ordenador, el ciclo vuelve a empezar.

El botón de encendido, abajo a la izquierda en la pantalla de bloqueo, abre un
menú para apagar, suspender, reiniciar, bloquear o cerrar sesión al momento.

Cada código sirve una sola vez, y hasta 3 minutos después de que el móvil muestre el siguiente, para que haya tiempo de escribirlo. Después de cada código incorrecto, el siguiente intento tiene que esperar medio segundo. No hay límite de códigos incorrectos.

## Ajustes {#settings}

Abre los ajustes introduciendo un **código de ajustes** en lugar de un código de desbloqueo.

| Ajuste | Valores |
| --- | --- |
| Nombre del portátil | `user@laptop` |
| Tiempo de desbloqueo por defecto para sesiones nuevas | 1–1440 minutos |
| Maximizar la app y mantenerla en primer plano | sí / no |
| Acción después del periodo de gracia | bloquear la pantalla, suspensión, cerrar sesión, reiniciar, apagar, nada (solo superposición, por defecto) |
| Segundos hasta la acción (periodo de gracia) | 10–600 segundos |
| Mostrar la cuenta atrás durante los últimos | desde 1 segundo hasta el periodo de gracia |
| Pausar el bloqueo | durante 0–1440 minutos (0 = hasta que se desactive) |
| Sesiones | registrar nuevas (código QR nuevo), quitar, desbloquear ahora, configurar el autenticador (volver a mostrar el código QR) |
| Código de ajustes | configurar el autenticador (volver a mostrar el código QR) |
| Mensajes de voz | grabar; reproducir X minutos antes del bloqueo o cuando se activa |
| Otros ordenadores | exportar los ajustes a un archivo, importar un archivo |

Mientras los ajustes están abiertos, el ordenador nunca se bloquea.

Los errores se pueden deshacer: **Atrás** vuelve al paso anterior durante la
configuración, y **Deshacer**, arriba en los ajustes, deshace quitar una sesión
o un mensaje de voz, una importación, una sesión nueva y las opciones
guardadas, hasta que se cierran los ajustes. Las actualizaciones conservan todos
los ajustes.

## Actualizaciones {#updates}

La versión de Linux (Flatpak) instala las actualizaciones sola al iniciarse y
después se reinicia con la nueva versión. Espera para reiniciarse mientras la
app se está configurando o los ajustes están abiertos, para que no se pierda
nada de lo que hayas introducido. En los ajustes, **Actualizaciones** muestra la
versión y permite buscar actualizaciones. En Windows, instala la nueva versión
desde este sitio web.

## Varios ordenadores {#several-computers}

Puedes usar las mismas sesiones y códigos en varios ordenadores. Exporta los
ajustes en un ordenador: así se guarda un archivo cifrado (con una contraseña
que tú eliges) en la carpeta Descargas. Cópialo en la carpeta Descargas del
otro ordenador e impórtalo allí, en el primer inicio o en los ajustes. El
nombre del portátil y la pausa son independientes en cada ordenador. Después de
cambiar los ajustes, vuelve a exportarlos e importarlos.

## Limitaciones {#limitations}

- La app se ejecuta como el usuario que ha iniciado sesión. Un niño que sepa
  usar un terminal puede detenerla. Ayuda tener una cuenta aparte para el niño,
  sin permisos de administrador.
- En una sesión de Wayland pura (sin XWayland), las apps no pueden forzar la
  pantalla completa. Bloquear, suspender y apagar siguen funcionando.
- El reloj del móvil no debe ir más de unos 30 segundos por delante del reloj
  del ordenador.
