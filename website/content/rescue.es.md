---
title: Rescate
weight: 3
---

## Cuando no puedes desbloquear el ordenador {#when-you-cant-unlock-the-computer}

Si has perdido el móvil con la aplicación de autenticación o los códigos no
funcionan, aún puedes volver al escritorio. Empieza por el paso más suave que
te sirva.

Si todavía tienes el **código de ajustes**, úsalo: introdúcelo en la pantalla
de bloqueo y después pausa el bloqueo o elige **Salir de la app (hasta el
próximo inicio de sesión)** en los ajustes.

## Linux {#linux}

La app se ejecuta como el usuario que ha iniciado sesión, así que puedes
detenerla desde una consola de texto del mismo usuario.

¿Instalada por primera vez antes de la versión 0.1.38? Entonces la app se sigue llamando `io.github.childtimekeeper.ChildTimeKeeper`: usa
ese nombre en los comandos de abajo. `flatpak list --app` muestra cuál tienes.

1. Pulsa **Ctrl + Alt + F2**. Aparece una pantalla negra con un inicio de
   sesión en modo texto. Si no aparece, prueba de **F3** a **F6**.
2. Inicia sesión con el nombre de usuario y la contraseña de la cuenta que
   bloquea la app.
3. Detén la app por ahora. Se vuelve a iniciar en el próximo inicio de sesión:

   ```
   flatpak kill io.github.niccokunzmann.ChildTimeKeeper
   ```

   O elimina la app por completo:

   ```
   flatpak uninstall --user io.github.niccokunzmann.ChildTimeKeeper
   rm ~/.config/autostart/io.github.niccokunzmann.ChildTimeKeeper.desktop
   ```

   Al desinstalarla se conservan los ajustes, así que si vuelves a instalar la
   app, vuelven a estar ahí. Para empezar de cero, [restablece la
   app](#reset-the-app).
4. Escribe `exit` y vuelve al escritorio con **Ctrl + Alt + F1**. En algunos
   ordenadores es **F7** o **F2**: pruébalas una tras otra.

Si la app se instaló sin `--user` (para todos los usuarios), quita `--user` y
ejecuta `sudo flatpak uninstall io.github.niccokunzmann.ChildTimeKeeper`.

## Windows {#windows}

1. Pulsa **Ctrl + Alt + Supr** y abre el **Administrador de tareas**.
2. Busca **ChildTimeKeeper** en *Procesos*, selecciónalo y elige
   **Finalizar tarea**. La app se vuelve a iniciar en el próximo inicio de
   sesión.
3. Para que no se inicie: en el Administrador de tareas, abre **Aplicaciones de
   arranque**, selecciona **Child Time Keeper** y elige **Deshabilitar**. Para
   eliminar la app, borra la carpeta `%LOCALAPPDATA%\Programs\ChildTimeKeeper`.

## Restablecer la app {#reset-the-app}

Al restablecerla se borran todos los ajustes de la app en este ordenador: las
sesiones, el código de ajustes, los mensajes de voz y el tiempo restante. Las
entradas de la aplicación de autenticación del móvil dejan de funcionar;
bórralas también allí. En el siguiente inicio, la app vuelve a preguntar cómo
configurarla.

Desinstalar la app y volver a instalarla **no** la restablece: los ajustes se
conservan hasta que los borres.

Con el código de ajustes: abre los ajustes, elige **Restablecer la app...**
abajo del todo y confirma con **Restablecer ahora**. Sin él, borra los ajustes
de la siguiente manera.

### Linux {#linux-1}

En un terminal, o en la consola de texto (consulta [Linux](#linux) más arriba):

```
flatpak kill io.github.niccokunzmann.ChildTimeKeeper
flatpak run io.github.niccokunzmann.ChildTimeKeeper --reset
```

Te pide que escribas `reset` antes de borrar nada. Después vuelve a iniciar la
app desde el menú de aplicaciones o vuelve a iniciar sesión.

Lo mismo a mano: `rm -r ~/.var/app/io.github.niccokunzmann.ChildTimeKeeper`
borra la carpeta de ajustes. Para desinstalar la app y borrar sus ajustes en un
solo paso:

```
flatpak uninstall --user --delete-data io.github.niccokunzmann.ChildTimeKeeper
```

¿La instalaste sin Flatpak (`make install`)? Ejecuta `child-time-keeper --reset`.
Los ajustes están en `~/.config/child-time-keeper`.

### Windows {#windows-1}

1. Cierra la app en el Administrador de tareas (consulta [Windows](#windows)
   más arriba).
2. Pulsa **Windows + R**, escribe `%LOCALAPPDATA%` y borra la carpeta
   **child-time-keeper**.
3. Vuelve a iniciar la app.

## Después {#afterwards}

Vuelve a configurar la app con un móvil nuevo: abre los ajustes con el código
de ajustes y elige **Configurar el autenticador** para cada sesión y para el
código de ajustes. Si no funciona ningún código, [restablece la
app](#reset-the-app) y configúrala de nuevo, o importa los ajustes que
exportaste antes desde otro ordenador.

Cualquiera que conozca la contraseña de la cuenta puede hacer lo mismo.
Mantenla fuera del alcance del niño o usa una contraseña que solo conozcan los
padres.

## Informar de un problema {#report-a-problem}

1. Abre los ajustes y elige **Informar de un problema → Guardar informe de
   depuración**. El informe se guarda en tu carpeta Descargas. Contiene el
   registro de la app y lo que la app sabe de este ordenador, pero ninguna
   clave del autenticador. Si la app no se inicia, créalo en un terminal:
   ```
   flatpak run io.github.niccokunzmann.ChildTimeKeeper --debug-report > report.txt
   ```
2. Elige **Informar de un problema** en los ajustes, o abre una
   [nueva incidencia en GitHub](https://github.com/niccokunzmann/restricted-screen-time/issues/new/choose),
   y adjunta el informe.
