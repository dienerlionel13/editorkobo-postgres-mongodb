# KoboToolbox Data Sync Tool 🔄

Herramienta para sincronizar datos entre **MongoDB** y **PostgreSQL** de KoboToolbox.

## Características

- 🔍 **Buscar** registros por ID en ambas bases de datos
- 📋 **Ver** datos de MongoDB, PostgreSQL JSON y PostgreSQL XML lado a lado
- ✏️ **Editar** campos individualmente con vista previa
- ✅ **Sincronizar** cambios a las 3 fuentes automáticamente
- 🗑️ **Eliminar** registros (MongoDB: borrado real, PostgreSQL: soft delete)

## Instalación

### Requisitos
- Python 3.8 o superior
- Acceso a MongoDB (10.111.111.18:27017)
- Acceso a PostgreSQL (10.111.111.18:5432)

### Pasos

1. **Configurar credenciales**
   
   Edita el archivo `.env` con tus credenciales:
   ```
   PG_USER=tu_usuario
   PG_PASSWORD=tu_contraseña
   ```

2. **Ejecutar la aplicación**
   
   Simplemente ejecuta:
   ```batch
   run.bat
   ```
   
   O manualmente:
   ```batch
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   python main.py
   ```

## Uso

1. **Buscar un registro**: Ingresa el ID y presiona Enter o clic en "Buscar"
2. **Ver datos**: Usa las pestañas para ver MongoDB, PostgreSQL JSON y XML
3. **Editar un campo**: Clic en el botón ✏️ junto al campo que deseas modificar
4. **Ver cambios pendientes**: Revisa la pestaña "Cambios Pendientes"
5. **Sincronizar**: Clic en "Sincronizar Cambios" para aplicar a todas las bases de datos
6. **Eliminar**: Clic en "Eliminar Registro" para borrar el registro

## Estructura del Proyecto

```
kobo_sync_tool/
├── main.py           # Aplicación principal con interfaz gráfica
├── db_handlers.py    # Manejadores de conexión a bases de datos
├── data_utils.py     # Utilidades para conversión JSON/XML
├── requirements.txt  # Dependencias de Python
├── .env              # Configuración de conexiones
├── .env.example      # Ejemplo de configuración
└── run.bat           # Script para ejecutar la aplicación
```

## Notas Importantes

- **MongoDB es la fuente principal** de los datos
- Al **sincronizar**, los cambios se aplican a:
  - MongoDB (documento original)
  - PostgreSQL columna `json`
  - PostgreSQL columna `xml` (generado automáticamente desde el JSON)
- Al **eliminar**:
  - MongoDB: se elimina el documento completamente
  - PostgreSQL: se vacían los campos JSON/XML y se marca como `deleted`

## Autor

Generado por KoboToolbox Data Sync Tool
