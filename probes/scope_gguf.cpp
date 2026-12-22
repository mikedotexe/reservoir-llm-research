// A single-model, single-sequence lab adapter for llama.cpp v1.2.0.
// The GGUF is opened read-only. KV lives only within this process.
#include "llama.h"
#include "gguf.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

namespace {
    constexpr int batch_size = 256;
    int capacity = 0;
    int used = 0;
    llama_model * model = nullptr;
    llama_context * ctx = nullptr;
    llama_batch_ext * batch = nullptr;
    const llama_vocab * vocab = nullptr;
    FILE * weights = nullptr;
    size_t offset = 0;
    int width = 0;
    int count = 0;
    ggml_to_float_t unpack = nullptr;
    std::vector<unsigned char> row;
}

extern "C" int scope_open_with_capacity(const char * path, int * dims, int requested) {
    if (model) return -1;
    if (requested < batch_size || requested > 8192) return -9;
    llama_backend_init();
    auto params = llama_model_default_params();
#ifdef SCOPE_CPU_MMAP
    // Repacking CPU weights can allocate almost another full copy of the model.
    params.n_gpu_layers = 0;
    params.load_mode = LLAMA_LOAD_MODE_MMAP;
    params.use_extra_bufts = false;
#else
    params.n_gpu_layers = 99;
#endif
    model = llama_model_load_from_file(path, params);
    if (!model) return -2;

    vocab = llama_model_get_vocab(model);
    count = llama_vocab_n_tokens(vocab);
    width = llama_model_n_embd_inp(model);
    gguf_context * gg = gguf_init_from_file(path, {true, nullptr});
    if (!gg) return -3;
    auto tensor = gguf_find_tensor(gg, "token_embd.weight");
    if (tensor < 0) { gguf_free(gg); return -4; }
    auto ne = gguf_get_tensor_ne(gg, tensor);
    if (ne[0] != width || ne[1] != count) { gguf_free(gg); return -5; }
    auto type = gguf_get_tensor_type(gg, tensor);
    row.resize(ggml_row_size(type, width));
    offset = gguf_get_data_offset(gg) + gguf_get_tensor_offset(gg, tensor);
    unpack = ggml_get_type_traits(type)->to_float;
    gguf_free(gg);
    weights = fopen(path, "rb");
    if (!weights || !unpack) return -6;

    auto cp = llama_context_default_params();
#ifdef SCOPE_CPU_MMAP
    cp.offload_kqv = false;
    cp.op_offload = false;
#endif
    cp.n_ctx = requested;
    cp.n_batch = cp.n_ubatch = batch_size;
    cp.n_threads = cp.n_threads_batch = 4;
    ctx = llama_init_from_model(model, cp);
    if (!ctx) return -7;
    batch = llama_batch_ext_init(ctx);
    if (!batch) return -8;
    capacity = requested;
    dims[0] = count;
    dims[1] = width;
    dims[2] = llama_vocab_bos(vocab);
    return 0;
}

extern "C" int scope_open(const char * path, int * dims) {
    return scope_open_with_capacity(path, dims, batch_size);
}

extern "C" int scope_eogs(int * ids, int limit) {
    if (!model || !ids || limit < count) return -1;
    int n = 0;
    for (int t = 0; t < count; ++t) {
        if (llama_vocab_is_eog(vocab, t)) ids[n++] = t;
    }
    return n;
}

extern "C" void scope_close() {
    capacity = used = 0;
    if (batch) llama_batch_ext_free(batch);
    if (ctx) llama_free(ctx);
    if (model) llama_model_free(model);
    if (weights) fclose(weights);
    batch = nullptr; ctx = nullptr; model = nullptr; weights = nullptr;
    llama_backend_free();
}

extern "C" int scope_tokenize(const char * text, int * ids, int max_ids) {
    return llama_tokenize(vocab, text, strlen(text), ids, max_ids, false, false);
}

extern "C" int scope_piece(int token, char * buf, int n) {
    if (token < 0 || token >= count) return -1;
    return llama_token_to_piece(vocab, token, buf, n, 0, true);
}

extern "C" int scope_embedding(int id, float * out) {
    if (id < 0 || id >= count || fseeko(weights, offset + id*row.size(), SEEK_SET)) return -1;
    if (fread(row.data(), 1, row.size(), weights) != row.size()) return -2;
    unpack(row.data(), out, width);
    // Gemma 4 rescales token lookups, but takes external embeddings as supplied.
    const float scale = std::sqrt(float(width));
    for (int i = 0; i < width; ++i) out[i] *= scale;
    return 0;
}

// Batch indices are local, but positions continue from the prefill. Invalidate
// the cursor on a failed decode so no caller reuses a partially written cache.
static int decode(const int * ids, int n, int slot, const float * vec, float * out) {
    const int start = used;
    used = 0;
    if (!ctx || !batch || !ids || !out || n < 1 || n > capacity - start ||
        slot < -1 || slot >= n || (slot >= 0 && !vec)) return -1;
    if (start == 0) llama_memory_clear(llama_get_memory(ctx), false);
    for (int base = 0; base < n; base += batch_size) {
        const int length = std::min(batch_size, n - base);
        llama_batch_ext_clear(batch);
        for (int i = 0; i < length; ++i) {
            const int t = base + i;
            if (ids[t] < 0 || ids[t] >= count) return -2;
            int idx = t == slot ? llama_batch_ext_add_embd(batch, 0, {vec, 1, size_t(width)})
                                : llama_batch_ext_add_token(batch, 0, ids[t]);
            llama_pos pos = start + t;
            if (idx != i || !llama_batch_ext_set_pos(batch, i, &pos)) return -3;
        }
        if (!llama_batch_ext_set_output_logits(batch, length-1, true)) return -4;
        if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch)) return -5;
    }
    auto logits = llama_get_logits_ith(ctx, -1);
    if (!logits) return -6;
    std::memcpy(out, logits, count*sizeof(float));
    used = start + n;
    return 0;
}

// The original entry point always resets KV, even between identical prompts.
extern "C" int scope_forward(const int * ids, int n, int slot, const float * vec, float * out) {
    used = 0;
    return decode(ids, n, slot, vec, out);
}

extern "C" int scope_step(int token, float * out) {
    if (!used) return -7;
    return decode(&token, 1, -1, nullptr, out);
}
