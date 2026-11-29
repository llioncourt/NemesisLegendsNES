# O jogo lê E6D0 nestas três verificações de dano. Restaurar o valor permite
# que o laço de desenho em p00:4230 continue a atualizar cenário e entidades.
foreach collision_read {0x9473 0x9649 0x9694} {
    set next [expr {$collision_read+3}]
    set condition [format {[debug read memory %d]==0x3a && [debug read memory %d]==0xd0 && [debug read memory %d]==0xe6} $collision_read [expr {$collision_read+1}] [expr {$collision_read+2}]]
    debug breakpoint create -address $collision_read -condition $condition -command {set ::damage_previous [debug read memory 0xe6d0]; poke 0xe6d0 1}
    debug breakpoint create -address $next -condition { [info exists ::damage_previous] } -command {poke 0xe6d0 $::damage_previous; unset ::damage_previous}
}

# Comando entregue ao driver pelo jogo, fase, setor e posição em unidades do motor.
set ::worldaudio [open [file join $::env(VRAM_SALIDA) sound.tsv] w]
puts $::worldaudio "ticks\tstage\tleg\tscroll\tcommand"
fconfigure $::worldaudio -buffering line
debug breakpoint create -address 0x4d6e -command {puts $::worldaudio "[machine_info time]\t[debug read memory 0xe301]\t[debug read memory 0xe309]\t[expr {[debug read memory 0xe302]+256*[debug read memory 0xe303]}]\t[reg A]"}
