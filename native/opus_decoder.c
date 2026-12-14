#include "py/dynruntime.h"
#include "opus.h"

extern char *global_stack;
extern char *scratch_ptr;

void *malloc(size_t size) {
    return m_malloc(size);
}

void free(void *pointer) {
    m_free(pointer);
}

void *realloc(void *pointer, size_t size) {
    return m_realloc(pointer, size);
}

void *memcpy(void *destination, const void *source, size_t size) {
    unsigned char *out = destination;
    const unsigned char *in = source;
    while (size--) {
        *out++ = *in++;
    }
    return destination;
}

void *memmove(void *destination, const void *source, size_t size) {
    unsigned char *out = destination;
    const unsigned char *in = source;
    if ((uintptr_t)out < (uintptr_t)in) {
        while (size--) {
            *out++ = *in++;
        }
    } else {
        while (size--) {
            out[size] = in[size];
        }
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

int abs(int value) {
    return value < 0 ? -value : value;
}

static mp_obj_t create_decoder(mp_obj_t rate_obj) {
    int rate = mp_obj_get_int(rate_obj);
    int size = opus_decoder_get_size(1);
    void *state = m_malloc(size);
    int result = opus_decoder_init(state, rate, 1);
    if (result != OPUS_OK) {
        m_free(state);
        mp_raise_ValueError("Unsupported Opus sample rate");
    }
    return mp_obj_new_bytearray_by_ref(size, state);
}
static MP_DEFINE_CONST_FUN_OBJ_1(create_decoder_obj, create_decoder);

static mp_obj_t decode_into(mp_obj_t state_obj, mp_obj_t packet_obj, mp_obj_t pcm_obj) {
    mp_buffer_info_t state;
    mp_buffer_info_t packet;
    mp_buffer_info_t pcm;
    mp_get_buffer_raise(state_obj, &state, MP_BUFFER_RW);
    mp_get_buffer_raise(packet_obj, &packet, MP_BUFFER_READ);
    mp_get_buffer_raise(pcm_obj, &pcm, MP_BUFFER_WRITE);
    if (state.len != opus_decoder_get_size(1) || ((uintptr_t)state.buf & 3)) {
        mp_raise_ValueError("Invalid mono Opus decoder state");
    }
    if (!packet.len || !pcm.len || (pcm.len & 1)
        || ((uintptr_t)pcm.buf & 1)) {
        mp_raise_ValueError("Invalid Opus packet or PCM buffer");
    }
    int samples = opus_decode(state.buf, packet.buf, packet.len, pcm.buf, pcm.len / 2, 0);
    if (samples < 0) {
        mp_raise_ValueError("Opus decoding failed");
    }
    return mp_obj_new_int(samples * 2);
}
static MP_DEFINE_CONST_FUN_OBJ_3(decode_into_obj, decode_into);

mp_obj_t mpy_init(mp_obj_fun_bc_t *self, size_t n_args, size_t n_kw, mp_obj_t *args) {
    MP_DYNRUNTIME_INIT_ENTRY
    scratch_ptr = m_malloc(120000);
    global_stack = scratch_ptr;
    mp_store_global(MP_QSTR__scratch, mp_obj_new_bytearray_by_ref(120000, scratch_ptr));
    mp_store_global(MP_QSTR_create, MP_OBJ_FROM_PTR(&create_decoder_obj));
    mp_store_global(MP_QSTR_decode_into, MP_OBJ_FROM_PTR(&decode_into_obj));
    mp_store_global(MP_QSTR_STATE_BYTES, mp_obj_new_int(opus_decoder_get_size(1)));
    MP_DYNRUNTIME_INIT_EXIT
}
