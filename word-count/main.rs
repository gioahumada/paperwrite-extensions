// rustc --target wasm32-unknown-unknown --crate-type cdylib -C opt-level=z -C strip=symbols main.rs
// The host discards the entire instance after each call.
#[no_mangle]
pub extern "C" fn input(len: usize) -> *mut u8 {
    vec![0; len].leak().as_mut_ptr()
}

#[no_mangle]
pub unsafe extern "C" fn run(ptr: *const u8, len: usize, _surface: u32) -> u64 {
    let bytes = std::slice::from_raw_parts(ptr, len);
    let (language, text) = std::str::from_utf8(bytes)
        .unwrap()
        .split_once('\0')
        .unwrap();
    let count = text
        .split_whitespace()
        .filter(|word| word.contains(char::is_alphanumeric))
        .count();
    let noun = match (language, count) {
        ("es", 1) => "palabra",
        ("es", _) => "palabras",
        (_, 1) => "word",
        _ => "words",
    };
    let result = format!("{count} {noun}").leak();
    (result.as_ptr() as u64) << 32 | result.len() as u64
}
