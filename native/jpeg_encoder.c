#include "py/dynruntime.h"

extern int jpeg_encode_qvga(const unsigned char *input, unsigned char *output,
    size_t capacity, int quality, int big_endian, unsigned char *workspace);

void *memcpy(void *destination, const void *source, size_t size) {
    unsigned char *out = destination;
    const unsigned char *in = source;
    while (size--) {
        *out++ = *in++;
    }
    return destination;
}

void *memset(void *destination, int value, size_t size) {
    unsigned char *out = destination;
    while (size--) {
        *out++ = (unsigned char)value;
    }
    return destination;
}

static mp_obj_t encode(mp_obj_t image_obj, mp_obj_t quality_obj, mp_obj_t endian_obj) {
    mp_buffer_info_t image;
    mp_get_buffer_raise(image_obj, &image, MP_BUFFER_READ);
    int quality = mp_obj_get_int(quality_obj);
    if (image.len != 320 * 240 * 2) {
        mp_raise_ValueError("Expected 320x240 RGB565 image");
    }
    if (quality < 1 || quality > 100) {
        mp_raise_ValueError("JPEG quality must be 1..100");
    }
    size_t capacity = 320 * 240 * 4 + 1024;
    unsigned char *output = m_malloc(capacity);
    unsigned char *workspace = m_malloc(320 * 3 * 17);
    int size = jpeg_encode_qvga(image.buf, output, capacity, quality,
        mp_obj_is_true(endian_obj), workspace);
    m_free(workspace);
    if (size < 0) {
        m_free(output);
        mp_raise_ValueError("JPEG encoding failed or output buffer full");
    }
    mp_obj_t result = mp_obj_new_bytes(output, size);
    m_free(output);
    return result;
}
static MP_DEFINE_CONST_FUN_OBJ_3(encode_obj, encode);

mp_obj_t mpy_init(mp_obj_fun_bc_t *self, size_t n_args, size_t n_kw, mp_obj_t *args) {
    MP_DYNRUNTIME_INIT_ENTRY
    mp_store_global(MP_QSTR_encode, MP_OBJ_FROM_PTR(&encode_obj));
    MP_DYNRUNTIME_INIT_EXIT
}
