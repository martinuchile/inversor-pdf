import streamlit as st
import fitz  # PyMuPDF
import numpy as np

def optimizar_notas(pdf_bytes, umbral_brillo=100, resolucion=4.0, calidad_jpeg=85):
    """
    Lee un PDF en memoria, detecta hojas oscuras, las invierte, 
    optimiza el contraste para impresión y comprime el resultado final.
    """
    doc_original = fitz.open(stream=pdf_bytes, filetype="pdf")
    doc_nuevo = fitz.open()

    for num_pagina in range(len(doc_original)):
        pagina = doc_original.load_page(num_pagina)
        matriz = fitz.Matrix(resolucion, resolucion)
        pix = pagina.get_pixmap(matrix=matriz)

        # Miramos el centro para ver si la hoja es oscura
        centro_x, centro_y = int(pix.width / 2), int(pix.height / 2)
        color_fondo = pix.pixel(centro_x, centro_y)
        brillo_promedio = sum(color_fondo[:3]) / 3

        if brillo_promedio < umbral_brillo:
            # 1. Convertimos la imagen a una matriz de numpy
            n_canales = pix.n
            img_original = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, n_canales)
            img_invertida = img_original.copy()
            
            # 2. Invertimos solo los colores RGB
            img_invertida[:, :, :3] = 255 - img_original[:, :, :3]
            
            # 3. Matar el gris: Convertir fondos casi blancos a BLANCO PURO
            gris_claro = (img_invertida[:, :, 0] > 200) & \
                         (img_invertida[:, :, 1] > 200) & \
                         (img_invertida[:, :, 2] > 200)
            img_invertida[gris_claro, :3] = [255, 255, 255]

            # 4. Aumentar el contraste de la tinta a NEGRO PURO
            tinta_oscura = (img_invertida[:, :, 0] < 150) & \
                           (img_invertida[:, :, 1] < 150) & \
                           (img_invertida[:, :, 2] < 150)
            img_invertida[tinta_oscura, :3] = [0, 0, 0]
            
            # 5. Rescatar las imágenes insertadas (diagramas, fotos, recortes)
            for img_info in pagina.get_image_info():
                bbox = img_info["bbox"]
                rect = fitz.Rect(bbox) * matriz 
                
                x0, y0 = max(0, int(rect.x0)), max(0, int(rect.y0))
                x1, y1 = min(pix.width, int(rect.x1)), min(pix.height, int(rect.y1))
                
                if x1 > x0 and y1 > y0:
                    img_invertida[y0:y1, x0:x1] = img_original[y0:y1, x0:x1]
            
            # 6. Volver a empaquetar como Pixmap de PyMuPDF
            pix_final = fitz.Pixmap(fitz.csRGB if n_canales in (3, 4) else fitz.csGRAY, 
                                    pix.width, pix.height, 
                                    img_invertida.tobytes(), 
                                    pix.alpha)
            
            # 7. Compresión JPEG en memoria
            imagen_comprimida = pix_final.tobytes("jpeg", calidad_jpeg)
            
            nueva_pagina = doc_nuevo.new_page(width=pagina.rect.width, height=pagina.rect.height)
            nueva_pagina.insert_image(nueva_pagina.rect, stream=imagen_comprimida)
            
        else:
            # Si la hoja ya es clara, la insertamos tal cual
            nueva_pagina = doc_nuevo.new_page(width=pagina.rect.width, height=pagina.rect.height)
            nueva_pagina.insert_image(nueva_pagina.rect, pixmap=pix)

    # Optimizamos la estructura del PDF final al exportar
    pdf_salida_bytes = doc_nuevo.tobytes(garbage=3, deflate=True)
    
    doc_nuevo.close()
    doc_original.close()
    
    return pdf_salida_bytes


# --- INTERFAZ DE STREAMLIT ---
st.set_page_config(page_title="Inversor GoodNotes", page_icon="📝")

st.title("Inversor de GoodNotes 📝➡️🖨️")
st.write("Sube tus apuntes con fondo oscuro. La app detectará automáticamente si la hoja es negra, la invertirá a blanco puro y mejorará la tinta para que no gastes de más al imprimir.")

st.markdown("### Ajustes de Compresión")
calidad = st.slider(
    "Nivel de calidad (Recomendado: 85). Si el PDF final es muy pesado, bájalo un poco.", 
    min_value=50, 
    max_value=100, 
    value=85
)

archivo_subido = st.file_uploader("Sube tu PDF aquí", type="pdf")

if archivo_subido is not None:
    if st.button("Optimizar PDF"):
        with st.spinner("Procesando y comprimiendo las páginas..."):
            try:
                pdf_bytes = archivo_subido.read()
                
                # Ejecutamos la función con la calidad elegida en el slider
                pdf_listo = optimizar_notas(pdf_bytes, calidad_jpeg=calidad)
                
                st.success("¡Documento procesado con éxito!")
                
                st.download_button(
                    label="⬇️ Descargar PDF Listo para Imprimir",
                    data=pdf_listo,
                    file_name=f"imprimir_{archivo_subido.name}",
                    mime="application/pdf"
                )
            except Exception as e:
                st.error(f"Ocurrió un error al procesar el archivo: {e}")
