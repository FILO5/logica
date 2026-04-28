# =============================================================
# SISTEMA INTELIGENTE DE OPTIMIZACIÓN DE INVENTARIO
# Archivo principal del servidor web (backend)
# =============================================================
# Este archivo usa Flask, un framework ligero de Python para
# crear aplicaciones web. Define las rutas (URLs) a las que
# responde el servidor y la lógica del algoritmo.
# =============================================================

# --- IMPORTACIONES ---
# Flask: el framework web que usamos para crear el servidor
# render_template: sirve archivos HTML desde la carpeta /templates
# request: permite leer los datos que envía el navegador
# jsonify: convierte diccionarios de Python a formato JSON
from flask import Flask, render_template, request, jsonify

# deque: estructura de datos de cola (útil para limitar el historial
# a un número fijo de entradas en el futuro)
from collections import deque

# json: módulo estándar de Python para manejar datos JSON
import json


# --- CREACIÓN DE LA APLICACIÓN ---
# Creamos la instancia principal de Flask.
# __name__ le dice a Flask dónde está el archivo actual,
# para que pueda encontrar la carpeta /templates y /static.
aplicacion = Flask(__name__)


# --- BASE DE DATOS EN MEMORIA ---
# Diccionario que actúa como base de datos temporal.
# Cada clave es el nombre del producto, y su valor es otro
# diccionario con:
#   - historial_ventas: lista de ventas por período (ej. semanas)
#   - tiempo_entrega:   semanas que tarda en llegar el pedido
#   - stock_seguridad:  unidades mínimas de reserva ante imprevistos
#
# NOTA: estos datos se pierden al reiniciar el servidor.
# Para persistencia real habría que usar una base de datos
# como SQLite o PostgreSQL.
base_productos = {
    "Producto A": {
        "historial_ventas": [45, 52, 48, 55, 50, 47, 53, 51, 49, 54],
        "tiempo_entrega": 2,    # semanas
        "stock_seguridad": 20   # unidades
    },
    "Producto B": {
        "historial_ventas": [20, 25, 18, 22, 24, 19, 21, 23, 20, 26],
        "tiempo_entrega": 1,
        "stock_seguridad": 10
    },
    "Producto C": {
        "historial_ventas": [100, 95, 110, 105, 98, 102, 107, 103, 99, 108],
        "tiempo_entrega": 3,
        "stock_seguridad": 50
    },
}


# =============================================================
# FUNCIONES DEL ALGORITMO DE OPTIMIZACIÓN
# =============================================================

def promedio_movil(historial_ventas, n=5):
    """
    Calcula el promedio móvil de las últimas N ventas.

    El promedio móvil suaviza las variaciones puntuales y da
    una estimación más estable de la demanda futura.

    Parámetros:
        historial_ventas (list): lista de ventas pasadas
        n (int): cantidad de períodos a considerar (por defecto 5)

    Retorna:
        float: promedio redondeado a 2 decimales
    """
    # Si no hay historial, la demanda estimada es cero
    if len(historial_ventas) == 0:
        return 0

    # Tomamos los últimos N registros si hay suficientes;
    # si no, usamos todos los disponibles
    ventana = historial_ventas[-n:] if len(historial_ventas) >= n else historial_ventas

    # Calculamos el promedio simple de la ventana
    return round(sum(ventana) / len(ventana), 2)


def punto_reposicion(demanda_promedio, tiempo_entrega, stock_seguridad):
    """
    Calcula el Punto de Reposición (ROP por sus siglas en inglés).

    El ROP es el nivel de inventario en el que se debe hacer
    un nuevo pedido para no quedarse sin stock mientras llega
    el proveedor.

    Fórmula:
        ROP = Demanda Promedio x Tiempo de Entrega + Stock de Seguridad

    Ejemplo:
        Si vendemos 50 ud/semana, el proveedor tarda 2 semanas
        y tenemos 20 ud de seguridad:
        ROP = 50 x 2 + 20 = 120 unidades

    Parámetros:
        demanda_promedio (float): ventas promedio por período
        tiempo_entrega (int): semanas hasta recibir el pedido
        stock_seguridad (float): colchón mínimo de unidades

    Retorna:
        float: punto de reposición redondeado a 2 decimales
    """
    return round(demanda_promedio * tiempo_entrega + stock_seguridad, 2)


def analizar_producto(nombre, datos):
    """
    Analiza un producto y devuelve todos sus indicadores calculados.

    Esta función combina promedio_movil() y punto_reposicion()
    para generar un resumen completo del estado del producto.

    Parámetros:
        nombre (str): nombre del producto
        datos (dict): diccionario con historial_ventas, tiempo_entrega
                      y stock_seguridad

    Retorna:
        dict: diccionario con todos los indicadores del producto,
              listo para enviarse como JSON al navegador
    """
    # Paso 1: calcular la demanda promedio con el promedio móvil
    promedio = promedio_movil(datos["historial_ventas"])

    # Paso 2: calcular el punto de reposición con esa demanda
    rop = punto_reposicion(promedio, datos["tiempo_entrega"], datos["stock_seguridad"])

    # Paso 3: devolver un diccionario con todos los datos relevantes
    return {
        "nombre":            nombre,
        "demanda_promedio":  promedio,
        "tiempo_entrega":    datos["tiempo_entrega"],
        "stock_seguridad":   datos["stock_seguridad"],
        "punto_reposicion":  rop,
        "historial_ventas":  datos["historial_ventas"],
    }


# =============================================================
# RUTAS DEL SERVIDOR (Endpoints)
# Cada @aplicacion.route define una URL a la que responde
# el servidor cuando el navegador hace una petición.
# =============================================================

@aplicacion.route("/")
def inicio():
    """
    Ruta principal: sirve la página de inicio.

    Cuando el usuario abre http://localhost:5000 en su navegador,
    Flask renderiza el archivo templates/index.html y le pasa
    la lista de productos ya analizados como variable 'productos'.
    """
    # Analizamos todos los productos y los pasamos al HTML
    resultados = [analizar_producto(nombre, datos) for nombre, datos in base_productos.items()]
    return render_template("index.html", productos=resultados)


@aplicacion.route("/api/productos")
def api_obtener_productos():
    """
    API: devuelve todos los productos en formato JSON.

    El JavaScript del frontend llama a esta URL para obtener
    la lista actualizada de productos sin recargar la página.

    Método HTTP: GET
    Respuesta: lista JSON con todos los productos y sus indicadores
    """
    resultados = [analizar_producto(nombre, datos) for nombre, datos in base_productos.items()]
    return jsonify(resultados)


@aplicacion.route("/api/agregar_producto", methods=["POST"])
def api_agregar_producto():
    """
    API: agrega un nuevo producto a la base de datos.

    El frontend envía un JSON con los datos del producto,
    el servidor lo valida, lo guarda y devuelve el análisis
    del producto recién creado.

    Método HTTP: POST
    Cuerpo esperado (JSON):
        {
            "nombre": "Arroz 1kg",
            "historial_ventas": [30, 35, 28, 32, 31],
            "tiempo_entrega": 2,
            "stock_seguridad": 15
        }
    Respuesta: JSON con los indicadores del nuevo producto
    """
    # Leemos el cuerpo de la petición como JSON
    cuerpo = request.get_json()

    # Extraemos y limpiamos el nombre (quitamos espacios al inicio/fin)
    nombre = cuerpo.get("nombre", "").strip()

    # Validación: el nombre es obligatorio
    if not nombre:
        # Código 400 = "Bad Request" (solicitud incorrecta)
        return jsonify({"error": "El nombre del producto es obligatorio"}), 400

    # Guardamos el nuevo producto en la base de datos en memoria
    base_productos[nombre] = {
        # Si no se envía historial, usamos lista vacía
        "historial_ventas": cuerpo.get("historial_ventas", []),
        # Si no se envía tiempo de entrega, usamos 1 semana por defecto
        "tiempo_entrega":   int(cuerpo.get("tiempo_entrega", 1)),
        # Si no se envía stock de seguridad, usamos 0 por defecto
        "stock_seguridad":  float(cuerpo.get("stock_seguridad", 0)),
    }

    # Devolvemos el análisis del producto recién creado
    return jsonify(analizar_producto(nombre, base_productos[nombre]))


@aplicacion.route("/api/registrar_venta", methods=["POST"])
def api_registrar_venta():
    """
    API: registra una nueva venta para un producto existente.

    Agrega la cantidad vendida al historial del producto,
    lo que actualiza automáticamente el promedio móvil y el ROP.

    Método HTTP: POST
    Cuerpo esperado (JSON):
        {
            "nombre": "Arroz 1kg",
            "cantidad": 38
        }
    Respuesta: JSON con los indicadores actualizados del producto
    """
    cuerpo = request.get_json()
    nombre   = cuerpo.get("nombre")
    cantidad = cuerpo.get("cantidad")

    # Validación: el producto debe existir en la base de datos
    if nombre not in base_productos:
        # Código 404 = "Not Found" (no encontrado)
        return jsonify({"error": "Producto no encontrado"}), 404

    # Agregamos la nueva venta al final del historial
    base_productos[nombre]["historial_ventas"].append(float(cantidad))

    # Devolvemos el análisis recalculado con el nuevo dato
    return jsonify(analizar_producto(nombre, base_productos[nombre]))


@aplicacion.route("/api/eliminar_producto", methods=["POST"])
def api_eliminar_producto():
    """
    API: elimina un producto de la base de datos.

    Método HTTP: POST
    Cuerpo esperado (JSON):
        { "nombre": "Arroz 1kg" }
    Respuesta: JSON confirmando la operación
    """
    cuerpo = request.get_json()
    nombre = cuerpo.get("nombre")

    # Validación: el producto debe existir antes de eliminarlo
    if nombre not in base_productos:
        return jsonify({"error": "Producto no encontrado"}), 404

    # Eliminamos el producto del diccionario
    del base_productos[nombre]

    # Confirmamos que la operación fue exitosa
    return jsonify({"ok": True, "mensaje": f"'{nombre}' eliminado correctamente"})


# =============================================================
# PUNTO DE ENTRADA
# Este bloque solo se ejecuta cuando corremos el archivo
# directamente con: python app.py
# No se ejecuta si otro módulo importa este archivo.
# =============================================================
if __name__ == "__main__":
    # debug=True: recarga automáticamente al guardar cambios
    #             y muestra errores detallados en el navegador.
    #             ¡Desactivar en producción!
    # port=5000:  el servidor escucha en http://localhost:5000
    aplicacion.run(debug=True, port=5000)
