from partida import validar_captura

def test_captura_y_repeticion():
    banderas = {"rojo": "FLAG{r}", "azul": "FLAG{a}"}
    aceptadas = set()
    assert not validar_captura("rojo", "FLAG{r}", banderas, aceptadas)
    assert not validar_captura("rojo", "", banderas, aceptadas)
    assert validar_captura("rojo", "FLAG{a}", banderas, aceptadas)
    assert not validar_captura("rojo", "FLAG{a}", banderas, aceptadas)
    assert validar_captura("azul", "FLAG{r}", banderas, aceptadas)
